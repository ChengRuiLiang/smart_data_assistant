# Agent Pipeline 详细设计文档

## 一、概述

Agent Pipeline 是 Smart Data Assistant 的核心推理引擎，基于 LangGraph StateGraph 构建。它接收用户的自然语言查询，通过多阶段处理将其路由到正确的外部业务 API，提取调用参数，执行 API 调用，最终生成自然语言回答。

### 核心设计理念

| 理念 | 说明 |
|------|------|
| **先路由再提取参数** | 槽位提取基于 RAG 匹配到的 API 的 `input_schema` 动态决定，不同 API 可有完全不同的入参 |
| **短路机制** | 参数微调/修正场景跳过意图分类和路由，直接复用上一轮 API |
| **Flash/主模型分离** | 上下文分析、意图分类等轻量任务使用 Flash 模型；参数提取、回答生成等复杂任务使用主模型 |
| **结构化输出 + 降级** | 所有 LLM 调用优先使用 `with_structured_output`，失败时降级为手动 JSON 解析 |
| **多轮上下文** | Redis intent_tracker 跨轮追踪 API 上下文，支持指代消解和参数继承 |

---

## 二、整体架构

### 图结构

```
ENTRY → context_resolve (判断对话类型 + 改写 query)
          ├─ (param_refinement/correction) → slot_fill → ... (短路，跳过 intent_parse + route)
          └─ (new_topic/follow_up) → intent_parse
                                        ├─ (general)    → general_reply → END
                                        ├─ (ambiguous)  → clarify → END
                                        ├─ (complex)    → decompose → route
                                        └─ (simple)     → route

route → (low confidence)   → degrade → END
      → (medium+/matched)  → slot_fill
                                  ├─ (缺失必填参数) → clarify → END / execute
                                  └─ (参数完整)     → execute
                                                        ├─ (有 sub_tasks) → synthesize → END
                                                        └─ (无 sub_tasks)  → answer → END
```

### 11 个处理节点

| 节点 | 模型 | 核心职责 |
|------|------|----------|
| `context_resolve` | Flash | 判断 turn_type、改写 query、预填上下文 |
| `intent_parse` | Flash | 意图分类：general/simple/complex/ambiguous |
| `decompose` | 主模型 | 将复杂查询拆解为 2-3 个子任务 |
| `route` | — | Milvus 混合检索匹配 API |
| `slot_fill` | 主模型 | 根据 API input_schema 动态提取参数 |
| `clarify` | — | 必填参数缺失时追问用户（最多 3 轮） |
| `execute` | — | httpx 调用外部 API，支持并行 |
| `answer` | 主模型 | 单 API 结果生成自然语言回答 |
| `synthesize` | 主模型 | 多 API 结果合并为综合分析 |
| `degrade` | — | 低置信度降级回复 + 记录 bad_case |
| `general_reply` | — | 闲聊固定回复（不调用 LLM） |

### 5 个条件路由函数

| 函数 | 位置 | 条件 | 目标 |
|------|------|------|------|
| `_route_after_context_resolve` | context_resolve → | turn_type in (param_refinement, correction) | slot_fill |
| | | 其他 | intent_parse |
| `_route_after_intent` | intent_parse → | general | general_reply |
| | | ambiguous | clarify |
| | | complex | decompose |
| | | simple | route |
| `_route_after_route` | route → | confidence == low | degrade |
| | | medium+ | slot_fill |
| `_route_after_slot_fill` | slot_fill → | needs_clarification | clarify |
| | | 参数完整 | execute |
| `_route_after_clarify` | clarify → | needs_clarification | END（等用户） |
| | | 追问超限 | execute |
| `_route_after_execute` | execute → | 有 sub_tasks | synthesize |
| | | 无 sub_tasks | answer |

---

## 三、状态模型 AgentState

`AgentState` 是一个 `TypedDict`，所有字段 `total=False`（均可缺省）。每个节点通过 `state.get()` 安全读取所需字段，处理后返回更新字典。

### 字段一览（按阶段分组）

#### 输入（由 chat router 构造）

| 字段 | 类型 | 说明 |
|------|------|------|
| `conversation_id` | `str` | 会话唯一标识，用于 Redis 上下文存取 |
| `user_id` | `str` | 用户标识（预留） |
| `user_query` | `str` | 用户原始输入文本 |
| `history` | `list[dict]` | 最近 N 轮对话历史（context_resolve 加载） |

#### 上下文分析（context_resolve 填充）

| 字段 | 类型 | 说明 |
|------|------|------|
| `turn_type` | `str` | 对话类型：`new_topic` / `follow_up` / `param_refinement` / `correction` |
| `resolved_query` | `str` | LLM 改写后的完整查询（已完成指代消解） |
| `category_hint` | `str` | 推断的业务分类（如 `sales`），供 RAG 过滤 |
| `prev_api_params` | `dict` | 上一轮 API 参数，供参数合并 |

#### 意图（intent_parse 填充）

| 字段 | 类型 | 说明 |
|------|------|------|
| `intent` | `str` | `simple` / `complex` / `ambiguous` / `general` |
| `needs_clarification` | `bool` | 是否需要追问（slot_fill 设置） |

#### 任务拆解（decompose 填充）

| 字段 | 类型 | 说明 |
|------|------|------|
| `sub_tasks` | `list[dict]` | 子任务列表：`[{query, api_hint, depends_on}]` |

#### 路由（route 填充）

| 字段 | 类型 | 说明 |
|------|------|------|
| `matched_api` | `str` | 匹配到的 API ID |
| `matched_api_endpoint` | `str` | API 调用地址（slot_fill 加载） |
| `matched_api_schema` | `dict` | input_schema（slot_fill 加载） |
| `rag_score` | `float` | RAG 检索得分（0~1） |
| `route_confidence` | `str` | `high` / `medium` / `low` |
| `sub_task_routes` | `list[dict]` | 复杂意图每个子任务的路由结果 |

#### 槽位（slot_fill 填充）

| 字段 | 类型 | 说明 |
|------|------|------|
| `api_params` | `dict` | 根据 input_schema 动态提取的参数 |
| `clarification_question` | `str` | 追问话术 |

#### 执行（execute 填充）

| 字段 | 类型 | 说明 |
|------|------|------|
| `api_responses` | `list[dict]` | 外部 API 原始返回（已归一化） |

#### 输出（answer/synthesize 填充）

| 字段 | 类型 | 说明 |
|------|------|------|
| `answer` | `str` | 自然语言回答 |
| `structured_data` | `dict` | 结构化数据（前端渲染用） |
| `followups` | `list[str]` | 推荐追问列表 |

#### 错误追踪

| 字段 | 类型 | 说明 |
|------|------|------|
| `errors` | `list[str]` | 各节点的错误信息 |

---

## 四、节点详细说明

### 4.1 context_resolve — 上下文分析（入口节点）

**功能**：判断当前消息的对话类型，必要时改写查询以消解指代和补全省略。

**输入**：
- `user_query`：当前用户输入
- `conversation_id`：会话 ID（用于加载 Redis 上下文）

**处理逻辑**：

1. 从 Redis 加载 `history:{id}` 和 `intent_tracker:{id}`
2. 无 tracker（首次对话或过期）→ 直接判定 `new_topic`，**不做 LLM 调用**
3. 有 tracker → Flash 模型 + `TurnTypeResult` structured_output 判断 turn_type
4. `new_topic` → 不改写，返回原始 query
5. `follow_up` / `param_refinement` / `correction` → `_rewrite_query()` 改写
6. `param_refinement` / `correction` → 预填 `matched_api` 和 `prev_api_params`（短路所需）

**输出**：
- `turn_type`：对话类型
- `resolved_query`：改写后的查询
- `category_hint`：业务分类推断
- `history`：对话历史（传递给下游）
- `matched_api`（仅 param_refinement/correction）
- `prev_api_params`（仅 param_refinement/correction）

**系统提示词摘要**：
- 分类：4 种 turn_type 的定义和判断原则（5 条规则）
- 改写：5 条规则（解析指代、补全省略、保持原意、完整独立、推断分类）

**路由决策**：
- `param_refinement` / `correction` → `slot_fill`（短路）
- `new_topic` / `follow_up` → `intent_parse`

---

### 4.2 intent_parse — 意图分类

**功能**：将用户消息分为四种意图类型。

**输入**：
- `user_query`：用户输入
- `history`：对话历史（优先使用 context_resolve 已加载的）

**处理逻辑**：

1. 复用 context_resolve 已加载的 history，避免重复 Redis 读取
2. Flash 模型 + `IntentResult` structured_output 分类
3. 失败时降级为原始 LLM 调用 + `parse_llm_json()`
4. 全部失败 → 默认 `general`（安全降级）
5. 将用户消息记录到 Redis 历史

**输出**：
- `intent`：`general` / `simple` / `complex` / `ambiguous`
- `history`：传递给下游

**系统提示词摘要**：
- 默认倾向 `general`，除非明确涉及业务数据
- 只要涉及具体业务数据（销售、库存、客户、财务等），归为 `simple` 或 `complex`

**路由决策**：
- `general` → `general_reply`
- `ambiguous` → `clarify`
- `complex` → `decompose`
- `simple` → `route`

---

### 4.3 decompose — 复杂查询拆解

**功能**：将复杂查询拆分为 2-3 个可独立执行的子任务。

**输入**：
- `user_query`：用户输入
- `history`：对话历史

**处理逻辑**：

1. 主模型 + `DecomposeResult` structured_output 拆解
2. LLM 判断 `sufficient=false` → 降级为 `simple` 意图（不拆解）
3. `_validate_sub_tasks()` 校验：
   - 数量 ≤ 3
   - 依赖索引只能引用前面的任务
   - 每个 query 不为空
4. 校验失败 → 降级为 `simple`

**输出**：
- `sub_tasks`：`[{query, api_hint, depends_on}]` 或空列表（降级时）
- `intent`：降级时改为 `"simple"`

---

### 4.4 route — RAG 路由匹配

**功能**：通过 Milvus 混合检索匹配最合适的 API。

**输入**：
- `resolved_query`（优先）或 `user_query`
- `category_hint`：业务分类过滤（可选）
- `sub_tasks`：子任务列表（复杂意图时）
- `history`：对话历史（fallback 增强）

**处理逻辑**：

**简单意图**：
1. 优先使用 `resolved_query`，fallback 到 `_enhance_query()`（历史拼接）
2. `hybrid_search(query, top_k=3, category_filter=category_hint)`
3. 取 Top-1 结果

**复杂意图**：
1. 对每个子任务独立搜索（query + api_hint）
2. 收集到 `sub_task_routes` 列表

**置信度映射**：
- `score ≥ 0.5` → `high`
- `0.3 ≤ score < 0.5` → `medium`
- `score < 0.3` → `low`

**输出**：
- `matched_api`：API ID
- `matched_api_endpoint`：空（由 slot_fill 从 DB 加载）
- `matched_api_schema`：空（由 slot_fill 从 DB 加载）
- `rag_score`：检索得分
- `route_confidence`：置信度
- `sub_task_routes`：复杂意图的路由列表

**路由决策**：
- `low` → `degrade`
- `medium+` → `slot_fill`

---

### 4.5 slot_fill — 动态槽位提取

**功能**：根据匹配到的 API 的 `input_schema` 动态提取调用参数。

**核心设计**：先路由再提取参数。不是基于固定字段列表，而是根据 API 的 JSON Schema 动态决定。

**输入**：
- `matched_api`：API ID
- `resolved_query`（优先）或 `user_query`
- `prev_api_params`：上一轮参数（param_refinement 时）
- `sub_task_routes`：子任务路由（复杂意图时）
- `history`：对话历史

**处理逻辑**：

**简单意图**：
1. `_load_api_schema()` 从 MySQL 加载 `input_schema` 和 `endpoint`
2. `_extract_params_for_api()` 主模型提取参数
3. `_merge_params()` 合并新旧参数（新覆盖旧，只保留 schema 定义的 key）
4. 检查必填参数完整性

**复杂意图**：
1. `_load_api_schemas_batch()` 批量加载所有 API schema
2. `asyncio.gather()` 并行提取每个子任务的参数
3. 任意子任务缺失必填参数 → 追问

**兼容性处理**：
- `SlotFillResult` 使用 `ConfigDict(extra="allow")`，兼容 Qwen 模型平铺参数行为
- 同时处理嵌套 `{"params": {...}}` 和平铺 `{key: value}` 两种格式

**输出**：
- `matched_api_endpoint`：API 调用地址
- `matched_api_schema`：input_schema
- `api_params`：提取的参数
- `needs_clarification`：是否缺失必填参数
- `clarification_question`：追问话术
- `sub_task_routes`：更新后的路由列表（复杂意图时，含 api_params）

**路由决策**：
- `needs_clarification=True` → `clarify`
- `needs_clarification=False` → `execute`

---

### 4.6 clarify — 追问

**功能**：必填参数缺失时追问用户补充。

**输入**：
- `clarification_question`：追问话术
- `conversation_id`：会话 ID

**处理逻辑**：
1. 从 Redis 读取 `clarify_count:{id}`
2. `count ≥ 3` → 重置计数，返回 `needs_clarification=False`（用已有参数执行）
3. `count < 3` → 递增计数，返回追问问题

**输出**：
- `answer`：追问问题
- `needs_clarification`：`True` → END（等用户回复），`False` → execute

---

### 4.7 execute — API 执行

**功能**：通过 httpx 调用外部业务 API。

**输入**：
- `matched_api`：API ID
- `matched_api_endpoint`：API 地址
- `api_params`：调用参数
- `sub_task_routes`：子任务路由（复杂意图时）

**处理逻辑**：

**简单意图**：
1. 检查 Redis 缓存（`cache:api:{api_id}:{md5(params)}`）
2. 缓存命中 → 直接返回
3. 缓存未命中 → `_call_single_api()` 调用 API
4. 成功时写入缓存（TTL=300s）

**复杂意图**：
1. `_load_endpoints_batch()` 批量加载 endpoint
2. `asyncio.gather()` 并行调用所有子任务 API
3. 低置信度/无匹配的子任务生成占位响应

**通用处理**：
- `_normalize_response()` 将外部 `Result<T>` 格式转为内部 `ApiResponse` 格式
- `_should_use_post()` 自动选择 GET/POST
- 模块级 `httpx.AsyncClient` 复用 TCP 连接

**执行后**：
- 保存 `last_ctx:{id}` 到 Redis（跨轮参数继承）
- 保存 `intent_tracker:{id}` 到 Redis（state=`executed`）

**输出**：
- `api_responses`：API 响应列表（已归一化）

---

### 4.8 answer — 单 API 回答生成

**功能**：基于单个 API 响应生成自然语言回答。

**输入**：
- `user_query`：用户原始查询
- `api_responses[0]`：API 响应

**处理逻辑**：
1. API 错误 → 记录 `bad_case` + 返回错误提示
2. `_build_answer_prompt()` 提取 records/fields/summary/narrative/llm_hint
3. 主模型生成 3-5 句话回答
4. LLM 失败 → 降级为 narrative 或原始记录数

**输出**：
- `answer`：自然语言回答
- `structured_data`：`{records, fields, visualization}`
- `followups`：推荐追问

---

### 4.9 synthesize — 多 API 结果合成

**功能**：合并多个子任务的 API 响应为统一回答。

**输入**：
- `user_query`：用户查询
- `api_responses`：所有子任务的 API 响应
- `sub_tasks`：子任务列表

**处理逻辑**：
1. 遍历每个子任务的响应，构建合并 prompt
2. 主模型生成 5-8 句话的综合分析
3. 指出多维数据间的关联

**输出**：
- `answer`：综合分析
- `structured_data`：`{records, fields, visualizations}`
- `followups`：合并后的推荐追问（≤5）

---

### 4.10 degrade — 降级回复

**功能**：路由低置信度时生成友好降级回复。

**处理逻辑**：
1. 记录 `bad_case` 到 MySQL（供后续分析优化）
2. 返回固定道歉提示

---

### 4.11 general_reply — 通用回复

**功能**：非数据查询（闲聊）的固定回复。不调用 LLM 或外部 API。

---

## 五、多轮上下文系统

### intent_tracker 机制

Redis Key：`intent_tracker:{conversation_id}`，TTL=3600s

```json
{
  "current_intent": "simple",
  "matched_api": "sales_by_product",
  "api_params": {"region": "华东", "year": "2026"},
  "state": "executed",
  "original_query": "查华东区域销售额",
  "category_hint": "sales",
  "resolved_query": "查询华东区域的销售额",
  "updated_at": "2026-04-29T10:30:00"
}
```

**状态流转**：

| 写入节点 | state 值 | 时机 |
|----------|----------|------|
| `slot_fill` | `awaiting_params` | 追问时（缺失必填参数） |
| `execute` | `executed` | API 执行成功后 |

**读取节点**：`context_resolve` 在每轮开始时读取，用于：
- 判断 turn_type（有无上一轮上下文）
- 预填 matched_api + prev_api_params（短路时）
- 作为 query 改写的上下文

### 参数合并流程

```
第 1 轮: "查华东区域销售额"
  → slot_fill 提取 {region: "华东", year: "2026"}
  → execute 保存 tracker: {api_params: {region: "华东", year: "2026"}}

第 2 轮: "换成西南的"
  → context_resolve: turn_type=param_refinement, prev_api_params={region:"华东", year:"2026"}
  → slot_fill 提取 {region: "西南"}
  → _merge_params: {region: "西南"} ∪ {region: "华东", year: "2026"} → {region: "西南", year: "2026"}
  → execute 保存 tracker: {api_params: {region: "西南", year: "2026"}}
```

### Query 改写示例

| 用户输入 | 上一轮上下文 | resolved_query | category_hint |
|----------|-------------|----------------|---------------|
| "换成西南的" | 查华东区域合同 | 查询西南区域的合同 | contract |
| "上个月的" | 各产品销售额 | 各产品上个月的销售额 | sales |
| "还有库存呢" | 查了销售额 | 各产品库存情况 | inventory |

---

## 六、基础设施交互

### 各节点的读写关系

| 节点 | Redis 读 | Redis 写 | MySQL 读 | MySQL 写 | Milvus | LLM |
|------|----------|----------|----------|----------|--------|-----|
| context_resolve | history, tracker | — | — | — | — | Flash |
| intent_parse | history（fallback） | history（append） | — | — | — | Flash |
| decompose | — | — | — | — | — | 主模型 |
| route | — | — | — | — | hybrid_search | — |
| slot_fill | last_ctx | tracker（追问时） | api_registry | — | — | 主模型 |
| clarify | clarify_count | clarify_count | — | — | — | — |
| execute | cache | last_ctx, tracker | api_registry（endpoint） | — | — | — |
| answer | — | — | — | bad_cases | — | 主模型 |
| synthesize | — | — | — | — | — | 主模型 |
| degrade | — | — | — | bad_cases | — | — |

### Redis Key 设计

| Key Pattern | 类型 | TTL | 用途 |
|-------------|------|-----|------|
| `history:{id}` | LIST | 3600s | 最近 10 条对话历史 |
| `intent_tracker:{id}` | STRING(JSON) | 3600s | 跨轮上下文追踪 |
| `last_ctx:{id}` | STRING(JSON) | 3600s | 上一轮 API 调用上下文 |
| `clarify_count:{id}` | STRING(int) | 1800s | 追问轮次计数 |
| `cache:api:{api_id}:{md5}` | STRING(JSON) | 300s | API 响应缓存 |
| `lock:conv:{id}` | STRING | 120s, NX | 会话级并发锁 |
| `slots:{id}` | STRING(JSON) | 3600s | 槽位快照 |

---

## 七、LLM 模型分配

| 模型 | 配置前缀 | 使用节点 | 用途 |
|------|----------|----------|------|
| 主模型 | `LLM_*` | decompose, slot_fill, answer, synthesize | 复杂推理（拆解、提取、生成） |
| Flash 模型 | `LLM_FLASH_*` | context_resolve, intent_parse | 轻量分类（turn_type、intent） |
| Embedding | `EMBEDDING_*` | retrieval (route), api_registry | 文本向量化（Dense 1024d） |

**结构化输出策略**：所有 LLM 节点使用 `with_structured_output(method="json_mode")`，失败时降级为手动 `parse_llm_json()`。

---

## 八、错误处理与降级

### 各节点的 fallback 策略

| 节点 | 错误场景 | Fallback |
|------|----------|----------|
| context_resolve | structured_output 失败 | 原始 LLM 调用 + parse_llm_json |
| context_resolve | 全部失败 | 默认 new_topic，不做改写 |
| intent_parse | structured_output 失败 | 原始调用 + parse_llm_json |
| intent_parse | 全部失败 | 默认 general |
| decompose | structured_output 失败 | 原始调用 + parse_llm_json |
| decompose | 全部失败 | 降级为 simple 意图 |
| decompose | 校验失败 | 降级为 simple 意图 |
| slot_fill | structured_output 失败 | 原始调用 + parse_llm_json |
| slot_fill | 全部失败 | 返回空参数 |
| answer | LLM 调用失败 | 使用 narrative 或记录数 |
| synthesize | LLM 调用失败 | 固定文本 |
| execute | 缓存异常 | 直接调用 API |
| execute | API 超时/错误 | 返回 error 响应 |

### 降级路径

```
route (low confidence) → degrade（记录 bad_case → END）
decompose (失败) → 降级为 simple → route → slot_fill → execute → answer
clarify (追问超限) → 用已有参数继续 execute
```

---

## 九、端到端示例

### 示例：多轮数据查询对话

#### 第 1 轮：新查询

**用户输入**："本月各产品销售额"

| 节点 | state 变化（关键字段） |
|------|----------------------|
| 初始 | `{user_query: "本月各产品销售额", conversation_id: "conv-001"}` |
| context_resolve | `turn_type: "new_topic"`, `resolved_query: "本月各产品销售额"`, `history: []` |
| intent_parse | `intent: "simple"` |
| route | `matched_api: "sales_by_product"`, `rag_score: 0.72`, `route_confidence: "high"` |
| slot_fill | `api_params: {start_date: "2026-04-01", end_date: "2026-04-30"}`, `needs_clarification: false` |
| execute | `api_responses: [{status: "success", data: {records: [...], fields: [...]}}]` |
| | Redis: `intent_tracker:{id}` = `{state: "executed", matched_api: "sales_by_product", api_params: {...}}` |
| answer | `answer: "本月各产品销售额如下：产品A 120万元..."`, `structured_data: {...}` |

#### 第 2 轮：参数修改（短路）

**用户输入**："换成西南区域"

| 节点 | state 变化（关键字段） |
|------|----------------------|
| 初始 | `{user_query: "换成西南区域"}` |
| context_resolve | `turn_type: "param_refinement"`, `resolved_query: "查询西南区域的各产品本月销售额"`, `category_hint: "sales"`, `matched_api: "sales_by_product"`, `prev_api_params: {start_date: "2026-04-01", end_date: "2026-04-30"}` |
| **跳过** | intent_parse、route（短路） |
| slot_fill | `api_params: {start_date: "2026-04-01", end_date: "2026-04-30", region: "西南"}`, `needs_clarification: false` |
| execute | `api_responses: [{...}]` |
| answer | `answer: "西南区域本月各产品销售额如下..."` |

#### 第 3 轮：进一步追问

**用户输入**："和库存一起看"

| 节点 | state 变化（关键字段） |
|------|----------------------|
| 初始 | `{user_query: "和库存一起看"}` |
| context_resolve | `turn_type: "follow_up"`, `resolved_query: "查看西南区域各产品本月销售额和库存"` |
| intent_parse | `intent: "complex"` |
| decompose | `sub_tasks: [{query: "西南区域各产品销售额", api_hint: "销售额"}, {query: "西南区域各产品库存", api_hint: "库存"}]` |
| route | `sub_task_routes: [{matched_api: "sales_by_product", ...}, {matched_api: "inventory_status", ...}]` |
| slot_fill | 两个子任务的 api_params 分别提取 |
| execute | `asyncio.gather()` 并行调用两个 API |
| synthesize | `answer: "西南区域本月数据如下：产品A销售额120万元，库存350件..."` |

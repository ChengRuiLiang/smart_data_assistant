# Agent 设计评估与优化建议

> 评估日期: 2026-04-28
> 当前版本: smart-data-assistant v0.1.0

---

## 一、当前架构概览

```
ENTRY → intent_parse (意图分类: simple/complex)
                    ├─ (complex)   → decompose → route
                    └─ (simple)    → route

route → (low confidence)   → degrade → END
      → (medium+/matched)  → slot_fill (根据API的input_schema动态提取参数)
                                  ├─ (缺失必填参数) → clarify → END
                                  └─ (参数完整)     → execute
                                                        ├─ (has sub_tasks) → synthesize → END
                                                        └─ (no sub_tasks)  → answer → END
```

节点实现状态:

| 节点 | 状态 | 说明 |
|------|------|------|
| intent_parse | ✅ 已实现 | 轻量意图分类，只返回 simple/complex |
| decompose | ✅ 已实现 | 复杂意图拆解为 2-3 个子任务 |
| route | ✅ 已实现 | Milvus 混合检索 (BM25 + dense + RRF)，支持多路路由 |
| slot_fill | ✅ 已实现 | 根据 API 的 input_schema 动态提取参数 |
| clarify | ✅ 已实现 | 必填参数缺失时追问，Redis 计数限 3 轮 |
| degrade | ✅ 已实现 | 低置信度降级回复，记录 bad_cases |
| execute | ❌ Stub | 应通过 httpx 调用外部业务 API |
| synthesize | ❌ Stub | 应合并多个子任务的 API 结果 |
| answer | ❌ Stub | 应基于单个 API 结果生成自然语言回答 |

---

## 二、场景走查结果

### 场景 1: 简单查询 — "各产品本月销售额"

```
intent_parse("simple") → route(命中 sales_by_product, high) 
→ slot_fill(提取 start_date/end_date) → execute → answer
```

**结论**: 链路通畅，但 execute 和 answer 是空壳，用户只能看到 "（回答占位）"。

### 场景 2: 复杂查询 — "各产品销售额和库存一起看"

```
intent_parse("complex") → decompose(拆为2个子任务) 
→ route(2路匹配: sales_by_product + inventory_status) 
→ slot_fill(只处理了第1个API) → execute(只调1个API)
```

**结论**: route 产出了 `sub_task_routes`（多路结果），但 slot_fill 和 execute 不消费它。复杂意图链路断裂。

### 场景 3: 多轮追问 — "换成上月的"

```
intent_parse("simple") → route(RAG搜索 "换成上月的") → 无命中 → degrade
```

**结论**: route 只用原始 user_query 做 RAG，不带上下文。多轮指代消解全部失效。

### 场景 4: 模糊查询 — "帮我看看"

```
intent_parse("simple") → route(低置信度) → degrade("暂时无法理解")
```

**结论**: 降级路径正常。

### 场景 5: 带参数查询 — "客户A欠我多少钱"

```
intent_parse("simple") → route(命中 customer_receivables) 
→ slot_fill(提取 customer_name="客户A") → execute(stub)
```

**结论**: 链路通畅，但无数据返回。

---

## 三、问题清单

### 级别 A — 链路断裂（不修复则系统不可用）

#### A1. execute / answer / synthesize 是空壳

**文件**: `app/agent/nodes/execute.py`, `answer.py`, `synthesize.py`

**现状**: 三个节点返回硬编码占位数据:
```python
# execute.py
return {"api_responses": []}

# answer.py
return {"answer": "（回答占位）", "structured_data": {}, "followups": []}
```

**影响**: 即使路由和参数提取完美，用户也只能看到 "（回答占位）"。

**修复方案**:

- **execute**: 
  1. 从 state 获取 `matched_api_endpoint` 和 `api_params`
  2. 用 httpx 调用外部业务 API（GET/POST 根据 API 配置）
  3. 超时 30 秒，失败重试 1 次
  4. 将原始响应存入 `api_responses`
  5. 复杂意图时，遍历 `sub_task_routes` 用 `asyncio.gather` 并行调用

- **answer**:
  1. 从 state 获取 `api_responses[0]`
  2. 利用 API 响应中的 `data.fields`, `data.summary`, `visualization.narrative`, `llm_hint` 构建 LLM prompt
  3. LLM 生成自然语言回答
  4. 透传 `structured_data`（表格数据 + 图表配置）和 `followups`（建议追问）

- **synthesize**:
  1. 从 state 获取 `api_responses`（多个子任务结果）
  2. LLM 合并多个结果为统一叙述
  3. 合并 `structured_data`，整合可视化配置

**预估工作量**: 中等

---

#### A2. 复杂意图链路断裂 — slot_fill / execute 不处理 sub_task_routes

**文件**: `app/agent/nodes/slot_fill.py`, `execute.py`

**现状**: 
- `route` 对每个 sub_task 独立做 RAG 搜索，产出 `sub_task_routes: [{matched_api, score, confidence}, ...]`
- `slot_fill` 只读取 `state["matched_api"]`（第 1 个），不遍历 `sub_task_routes`
- `execute` 同样只处理单个 API

**影响**: 复杂意图（"销售额和库存一起看"）完全不可用。

**修复方案**:

slot_fill 增加多 API 遍历逻辑:
```python
# slot_fill_node 中
sub_task_routes = state.get("sub_task_routes", [])
if sub_task_routes:
    # 对每个子任务路由结果分别加载 schema 并提取参数
    all_params = []
    for route_info in sub_task_routes:
        api_id = route_info["matched_api"]
        schema = await _load_api_schema(api_id)
        params = await _extract_params(user_query, schema, history)
        all_params.append({**route_info, "api_params": params})
    return {"sub_task_params": all_params, ...}
```

execute 增加并行调用:
```python
# execute_node 中
if sub_task_routes:
    tasks = [_call_api(route) for route in sub_task_routes]
    responses = await asyncio.gather(*tasks, return_exceptions=True)
```

**预估工作量**: 中等

---

#### A3. 用户消息未记录到 history（回归缺陷）

**文件**: `app/agent/nodes/intent_parse.py`

**现状**: 重设计时删除了 `append_history(conversation_id, "user", user_query)` 调用。chat.py 只记录 assistant 回复。

**影响**: Redis history 中只有助手回答，没有用户问题。LLM 看到的历史是:
```
助手: 2026年4月各产品销售额...  (用户问了什么? 不知道)
助手: ???                        (上下文完全丢失)
```
多轮对话 LLM 无法理解当前问题在问什么。

**修复方案**: 在 intent_parse_node 中恢复用户消息记录:
```python
if conversation_id:
    from app.services.session import append_history
    await append_history(conversation_id, "user", user_query)
```

**预估工作量**: 3 行代码

---

#### A4. 多轮追问路由失败 — route 缺少上下文增强

**文件**: `app/agent/nodes/route.py`

**现状**: route 仅用 `state["user_query"]` 做 RAG 搜索。用户说 "换成上月的"，这个 query 本身不包含任何 API 相关信息，RAG 无法命中。

**典型失败场景**:
- "换成上月的" → route 不知道之前在查销售
- "再看看库存呢" → route 不知道用户刚查完销售
- "对比一下" → route 不知道要对比什么

**修复方案**: route 拼接历史上下文增强搜索 query:
```python
async def route_node(state: AgentState) -> dict:
    query = state.get("user_query", "")
    history = state.get("history", [])
    
    # 上下文增强: 拼接最近1-2轮历史，帮助理解指代
    if history:
        recent = [msg.get("content", "")[:100] for msg in history[:2]]
        search_query = f"{query} {' '.join(recent)}".strip()
    else:
        search_query = query
    
    results = await hybrid_search(search_query, top_k=3)
```

**预估工作量**: 小

---

### 级别 B — 设计缺失（影响回答质量）

#### B1. input_schema 缺少 required 和 description 字段

**文件**: 测试数据、API 注册规范

**现状**: 当前 input_schema 格式:
```json
{
  "type": "object",
  "properties": {
    "start_date": {"type": "string"},
    "end_date": {"type": "string"},
    "top_n": {"type": "integer", "default": 20}
  }
}
```

问题:
- 无 `required` 数组 → slot_fill 无法判断哪些参数必填，追问无法精准触发
- 无 `description` → LLM 不知道 `start_date` 是 "查询开始日期，格式 YYYY-MM-DD"
- 无 `enum`/`examples` → LLM 无法知道参数的有效取值范围

**建议规范**:
```json
{
  "type": "object",
  "required": ["start_date", "end_date"],
  "properties": {
    "start_date": {
      "type": "string",
      "description": "查询开始日期，格式 YYYY-MM-DD",
      "examples": ["2026-04-01"]
    },
    "end_date": {
      "type": "string",
      "description": "查询结束日期，格式 YYYY-MM-DD",
      "examples": ["2026-04-30"]
    },
    "top_n": {
      "type": "integer",
      "description": "返回前N条记录",
      "default": 20
    }
  }
}
```

同时更新前端表单模板 (`ApiFormDialog.vue`) 的默认 schema。

**预估工作量**: 小

---

#### B2. 参数跨轮继承缺失

**现状**: 旧设计用 Redis `slots:{conversation_id}` 做参数继承（time_range 会话级保留，product 单轮保留）。重设计后删除了这套机制。

**影响**: 用户说 "换成上月的"，slot_fill 不知道:
- 之前在查哪个 API（`sales_by_product`）
- 之前提取了什么参数（`product=智能手环Pro`）
- 只需把时间从 "本月" 改为 "上月"

**修复方案**: 
1. 在 Redis 中持久化 `last_api_params:{conversation_id}`，记录上一轮的 matched_api + api_params
2. slot_fill 加载上一轮参数作为上下文，LLM 只需提取变化的部分
3. TTL 1 小时，与会话同步过期

```python
# slot_fill_node 中
prev_api = await get_last_api(conversation_id)
prev_params = await get_last_params(conversation_id)
# 传给 LLM: "上一轮查的是 sales_by_product，参数: {start_date: ..., end_date: ...}"
# "当前用户说 '换成上月'，只需要修改时间参数"
```

**预估工作量**: 小

---

#### B3. 时间语义解析缺少当前日期注入

**文件**: `app/agent/nodes/slot_fill.py`

**现状**: slot_fill 的 prompt 要求 LLM 将 "本月" 转为日期范围，但 LLM 不知道当前日期。

**影响**: LLM 可能输出过期的日期（如 "2024-04-01" 而非 "2026-04-01"），或者格式不一致。

**修复方案**: 在 extraction_prompt 中注入当前日期:
```python
from datetime import date

today = date.today()
prompt_prefix = f"当前日期: {today.isoformat()}\n\n"
```

**预估工作量**: 2 行代码

---

#### B4. intent_parse 对模糊输入无防御

**文件**: `app/agent/nodes/intent_parse.py`

**现状**: 用户说 "帮我看看"、"查一下" 这类过于模糊的输入，intent_parse 返回 `intent="simple"`，然后 route 命中不了 → degrade。

虽然功能上降级是正确的，但这个判断本应在 intent_parse 阶段就识别出来，避免浪费 route 的 RAG 调用。

**修复方案**: intent_parse 增加第三种意图 `intent="ambiguous"`，直接走 clarify 节点:
```python
class IntentResult(BaseModel):
    intent: str = Field(description="simple / complex / ambiguous")
```

graph 中增加:
```python
def _route_after_intent(state):
    if state.get("intent") == "ambiguous":
        return "clarify"  # 直接问用户想查什么
    if state.get("intent") == "complex":
        return "decompose"
    return "route"
```

**预估工作量**: 小

---

### 级别 C — 体验优化

#### C1. SSE 事件未区分节点类型

**文件**: `app/routers/chat.py`

**现状**: 所有节点都发 `event: "thinking"`，前端无法区分:
- 正在匹配 API（可以显示 "正在查找相关数据源..."）
- 正在提取参数（可以显示 "正在分析查询条件..."）
- 正在调用 API（可以显示 "正在获取数据..."）

**修复方案**: 根据节点名称映射不同的展示文案:
```python
NODE_LABELS = {
    "intent_parse": "理解您的问题",
    "route": "匹配数据源",
    "slot_fill": "分析查询条件",
    "execute": "获取数据",
    "answer": "生成回答",
}
```

---

#### C2. 无会话并发锁

**文件**: `app/routers/chat.py`

**现状**: `session.py` 提供了 `acquire_lock` / `release_lock`，但 chat.py 没使用。同一会话的并发请求可能导致 Redis 状态混乱（槽位覆盖、历史乱序）。

**修复方案**: 在 chat.py 的 event_generator 中加锁:
```python
if not await acquire_lock(request.conversation_id):
    yield {"event": "error", "data": '{"event":"error","data":"请求处理中，请稍候"}'}
    return
try:
    # ... 执行 graph
finally:
    await release_lock(request.conversation_id)
```

---

#### C3. LLM 调用无重试

**现状**: 所有节点的 LLM 调用失败后直接降级，无重试。偶发的网络抖动或 429 限流会导致不必要的降级。

**修复方案**: 在 `get_llm()` 配置中启用重试:
```python
ChatOpenAI(
    max_retries=2,
    timeout=30,
)
```

---

#### C4. 无查询缓存

**文件**: `app/services/cache.py`（已实现但未被调用）

**现状**: cache.py 实现了基于 Redis 的查询缓存（MD5 key, 5min TTL），但 execute 节点未使用。相同参数的重复查询每次都重新调 API。

**修复方案**: execute 调用前检查缓存，命中则直接返回。

---

#### C5. bad_cases 表未被充分利用

**现状**: degrade 节点记录了低置信度场景到 bad_cases，但其他失败场景（API 调用失败、LLM 解析失败）未记录。

**建议**: 在 execute 失败、answer 失败时也记录 bad_case，包含 failure_reason 和 matched_api，方便后续分析优化 RAG 和 API。

---

## 四、修复优先级总表

| 优先级 | 编号 | 修复项 | 文件 | 工作量 |
|--------|------|--------|------|--------|
| **P0** | A3 | 恢复用户消息记录到 history | intent_parse.py | 3行 |
| **P0** | A4 | route 增加上下文增强（拼接历史） | route.py | 小 |
| **P0** | B3 | slot_fill 注入当前日期 | slot_fill.py | 2行 |
| **P0** | A1 | 实现 execute（httpx 调用外部 API） | execute.py | 中 |
| **P0** | A1 | 实现 answer（LLM 生成自然语言回答） | answer.py | 中 |
| **P1** | A2 | slot_fill 支持 sub_task_routes 多 API 遍历 | slot_fill.py | 中 |
| **P1** | A2 | execute 支持多 API 并行调用 | execute.py | 中 |
| **P1** | A1 | 实现 synthesize（LLM 合并多结果） | synthesize.py | 中 |
| **P1** | B1 | 规范 input_schema（加 required/description） | 测试数据 + 前端模板 | 小 |
| **P2** | B2 | 恢复参数跨轮继承（Redis 存 api_params 快照） | slot_fill.py + session.py | 小 |
| **P2** | B4 | intent_parse 增加 ambiguous 意图 | intent_parse.py + graph.py | 小 |
| **P2** | C1 | SSE 事件区分节点类型 | chat.py | 小 |
| **P2** | C2 | 会话并发锁 | chat.py | 小 |
| **P3** | C3 | LLM 调用启用重试 | llm.py | 1行 |
| **P3** | C4 | execute 接入查询缓存 | execute.py + cache.py | 小 |
| **P3** | C5 | 扩展 bad_cases 记录范围 | execute.py, answer.py | 小 |

---

## 五、建议实施阶段

### 阶段 1: 修复断裂 + 最小可用

完成 P0 项。系统可以实现:
```
用户: "各产品本月销售额"
Agent: "2026年4月各产品销售数据如下：智能手环Pro以125.86万元排名第一..."
```

### 阶段 2: 完善复杂意图 + 多轮对话

完成 P1 项。系统可以实现:
```
用户: "各产品销售额和库存一起看"
Agent: "销售和库存数据如下：[销售表格] [库存表格]...建议: 想看库存预警吗？"

用户: "换成上月的"
Agent: "已切换到2026年3月数据..."
```

### 阶段 3: 体验打磨

完成 P2 + P3 项。包括模糊输入处理、SSE 加载状态优化、并发控制等。

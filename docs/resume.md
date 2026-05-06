# 个人简历

---

## 个人信息

| 项目 | 内容 |
|------|------|
| 姓名 | [请填写] |
| 学历 | [请填写] |
| 工作年限 | [请填写] |
| 期望职位 | Python 后端工程师 / AI 应用开发工程师 |
| 邮箱 | [请填写] |
| GitHub | [请填写] |

---

## 个人技能

- **编程语言**：Python（精通，3 年以上）、TypeScript/JavaScript（熟悉）、SQL
- **后端框架**：FastAPI、Pydantic、SQLAlchemy、httpx
- **AI/LLM 技术栈**：LangChain、LangGraph、OpenAI 兼容 API（Chat Completions / Function Calling / Structured Output）、RAG、Milvus 向量检索、BM25 稀疏检索、Re-rank 增强
- **数据库与中间件**：MySQL、Redis、Milvus、MinIO、Elasticsearch、SQL Server
- **前端**：Vue 3 + TypeScript + Vite + Element Plus + ECharts
- **部署与运维**：Docker Compose、Linux、Git
- **领域能力**：LangGraph 多智能体编排、SSE 流式架构、多轮对话上下文管理、多通道混合检索、LLM 降级容错策略、产品规格书自动生成

---

## 工作经历

### [公司名称] — 后端开发工程师 / AI 应用开发

*[起止时间]*

- 主导设计并开发了两套基于 LangGraph 的 AI 智能助手后端系统，服务于企业内部业务场景
- 构建基于 RAG（检索增强生成）和 Multi-Agent 的多通道智能检索与问答系统
- 设计并实现 LLM 模型调度、降级容错、结构化输出等多层可靠性保障机制
- 负责从架构设计到容器化部署的全链路交付，系统均运行于内网私有化环境

---

## 项目经历

### 项目一：TW-LLM — B2B 售前智能助手（多智能体 RAG 系统）

**项目描述**：面向微波/毫米波天线制造企业的 B2B 售前 AI 助手，实现产品规格书自动生成、技术方案设计推荐、产品数据库智能查询和通用问答四大核心能力。系统由 LangGraph 多智能体工作流驱动，结合多通道检索增强生成，服务于西安恒达微波技术开发有限公司的产品线。

**技术栈**：Python / FastAPI / LangChain + LangGraph / Milvus / Elasticsearch / MySQL / MinIO / Docker / OneAPI 网关

**个人职责与核心贡献**：

- **多智能体工作流设计**：基于 LangGraph StateGraph 构建 12 节点、11 条边的条件状态图，包含 1 个路由智能体 + 4 个执行智能体（规格书生成 / 方案设计 / 产品查询 / 通用问答）。实现 Fan-out 并行分发，多意图场景下通过 Send 对象将子任务并发送至不同 Agent 同时执行，最终 LLM 聚合结果
- **四通道混合检索系统**：构建 Milvus 密集向量（BGE-M3/Qwen3-Embedding-8B）+ BM25 稀疏向量混合搜索、Elasticsearch 全文检索、AC 自动机 Trie 模糊匹配、SQL Server 精确查询四大检索通道，配合外部 Re-ranker 服务重排序提升相关性
- **智能降级容错体系**：IntentAgent 三级降级（Function Calling → JSON 指令 → 兜底规则），DesignAgent 失败模式检测与自动回退，ProductDBSearchTool 四级放宽策略重试（exact → 移除增益/驻波 → 仅名称+频率 → 仅名称）
- **LLM 模型调度层**：统一管理 5 个模型端点（GLM-4 / DeepSeek / Qwen3-Max / Qwen3-VL / 千帆），实现 thinking 模式兼容适配（DashScope / GLM 原生 / OpenAI 通用三种参数格式），支持各 Agent 独立配置专属模型和 API 端点
- **SSE 流式架构**：设计跨线程事件循环的流式通信方案——生产者在线程池 Worker 中运行 LangGraph astream，通过 `asyncio.run_coroutine_threadsafe` 写入主事件循环的 `asyncio.Queue`，消费者逐条推送 SSE 事件（含进度/消息分片/完成/错误事件）
- **DOCX 规格书自动生成**：LLM 结构化输出 → Markdown 模板（天线 5 章节 / 馈线 3 章节）→ python-docx 文件生成 → MinIO 存储 → 历史版本管理，支持短路复用高分历史规格书
- **产品搜索引擎**：基于 AC 自动机 Trie + Levenshtein 编辑距离实现产品名/型号模糊匹配，组合评分公式 `0.85 × model_similarity + 0.15 × name_similarity`，并行配备 Milvus H-Search 补充通道
- **业务数据持久化**：设计售前会话、Agent 执行记录、规格书生成、用户反馈 4 张 MySQL 业务表 + SQLAlchemy ORM 服务层，支持会话统计、版本管理和成本累加

---

### 项目二：Smart Data Assistant — 智能数据查询 Agent 平台

**项目描述**：企业级自然语言数据查询平台，作为 Agent 层桥接用户对话与外部业务 API。用户通过多轮自然语言对话查询分散在多个业务系统中的数据（销售、库存、合同、客户等），系统自动完成上下文分析、意图分类、RAG API 路由、动态参数提取、外部 API 调用和结果整合生成。配套 Vue 3 前端提供 Chat 交互、API 注册管理和 RAG 检索测试功能。

**技术栈**：Python / FastAPI / LangChain + LangGraph / Milvus / Redis / MySQL / httpx / Vue 3 + TypeScript + Element Plus

**个人职责与核心贡献**：

- **11 节点 LangGraph 管线设计**：构建「上下文分析 → 意图分类 → 复杂拆解 → RAG 路由 → 动态槽位提取 → API 执行 → 答案生成」全流程，含 6 个条件路由函数实现分支决策，支持简单/复杂/模糊/闲聊四种意图的多路径处理
- **多轮对话上下文系统**：Flash 模型驱动的对话类型判断（new_topic / follow_up / param_refinement / correction），LLM 指代消解与省略补全，参数修正场景短路跳过意图分类和 RAG 路由直接复用上一轮 API，减少 2 次 LLM 调用和 1 次向量检索。Redis intent_tracker 跨轮追踪 matched_api 和 api_params，实现参数增量合并
- **Milvus 混合检索 API 路由**：Dense 向量（1024d）+ BM25 稀疏向量双路召回 + RRF 融合排序，置信度三级分级路由（≥0.5 直接执行 / 0.3-0.5 需确认 / <0.3 降级），业务分类过滤缩小搜索空间，未匹配记录 bad_case 至 MySQL 持续优化
- **Schema 驱动的动态槽位提取**：根据 RAG 匹配到的 API 的 `input_schema`（JSON Schema 格式）动态决定提取哪些参数字段，非固定字段列表。兼容 Qwen 模型参数平铺行为（`ConfigDict(extra="allow")`），复杂意图下 `asyncio.gather` 并行提取多子任务参数
- **外部 API 执行引擎**：模块级 `httpx.AsyncClient` TCP 连接复用，GET/POST 自动选择，多 API 并行调用 + 响应格式归一化处理，Redis TTL 缓存（MD5(params) 作为 key，5 分钟过期）
- **Vue 3 全栈前端**：Chat 页面（SSE 流式消费 + 思考过程可视化 + 追问建议）、API Registry CRUD 管理页、RAG 检索测试页，Pinia 状态管理，Axios REST + Fetch SSE 双通道
- **工程保障**：Redis 分布式会话锁防并发、X-API-Key 认证中间件、Milvus 查询注入校验、集成测试覆盖核心 API、Langfuse 链路追踪（LangGraph callback handler）

---

> 以上项目均为独立负责从架构设计到部署交付的全链路开发，可提供代码和详细设计文档。

# Smart Data Assistant — 项目整体架构图

## 一、系统全局架构

```mermaid
graph TB
    subgraph Frontend["前端 (Vue 3 + Vite)"]
        ChatPage["Chat 页面<br/>SSE 流式对话"]
        RegistryPage["Registry 页面<br/>API 注册 CRUD"]
        RagPage["RAG 页面<br/>检索测试"]
    end

    subgraph Gateway["API 网关 / 中间件"]
        CORS["CORS 中间件"]
        Auth["ApiKeyMiddleware<br/>X-API-Key 认证"]
        Health["GET /health<br/>基础设施健康检查"]
    end

    subgraph Routers["FastAPI 路由层"]
        ChatRouter["POST /api/chat<br/>SSE 流式聊天"]
        ApiRouter["API Registry CRUD<br/>+ RAG 检索"]
        Stubs["Internal Stubs<br/>sales / inventory / customer"]
    end

    subgraph Agent["LangGraph 智能体层"]
        CR["context_resolve<br/>上下文分析"]
        IP["intent_parse<br/>意图分类"]
        DC["decompose<br/>复杂查询拆解"]
        RT["route<br/>RAG 路由匹配"]
        SF["slot_fill<br/>动态槽位提取"]
        EX["execute<br/>API 调用执行"]
        AN["answer<br/>回答生成"]
        SY["synthesize<br/>多维度汇总"]
        CL["clarify<br/>追问"]
        DG["degrade<br/>降级"]
        GR["general_reply<br/>通用回复"]
    end

    subgraph Services["业务服务层"]
        Session["session<br/>会话/锁/上下文"]
        Retrieval["retrieval<br/>Milvus 混合检索"]
        Cache["cache<br/>API 响应缓存"]
        Registry["api_registry<br/>注册表 CRUD"]
        BadCase["bad_case<br/>Bad Case 记录"]
    end

    subgraph Infra["基础设施层"]
        MySQL[("MySQL<br/>会话/API注册/bad_cases")]
        Redis[("Redis<br/>历史/缓存/锁/上下文")]
        Milvus[("Milvus<br/>向量检索 (Dense+BM25)")]
        LLM["LLM API<br/>主模型 / Flash / Embedding"]
    end

    subgraph External["外部业务 API"]
        ExtSales["销售 API"]
        ExtInventory["库存 API"]
        ExtContract["合同 API"]
        ExtMore["..."]
    end

    Frontend -->|"HTTP + SSE"| Gateway
    Gateway --> Routers
    ChatRouter -->|"astream()"| Agent
    ApiRouter --> Registry
    ApiRouter --> Retrieval

    Agent --> Services
    Services --> Infra

    EX -->|"httpx AsyncClient"| External
    RT --> Retrieval
    Retrieval --> Milvus
    Retrieval --> LLM
```

## 二、Agent Pipeline 状态图（核心流程）

```mermaid
stateDiagram-v2
    [*] --> context_resolve : 用户消息进入

    context_resolve --> slot_fill : param_refinement / correction<br/>(短路，跳过意图+路由)
    context_resolve --> intent_parse : new_topic / follow_up

    intent_parse --> general_reply : general (闲聊)
    intent_parse --> clarify : ambiguous (模糊)
    intent_parse --> decompose : complex (复杂查询)
    intent_parse --> route : simple (简单查询)

    decompose --> route : 拆解为子任务

    route --> degrade : low confidence
    route --> slot_fill : medium+ confidence

    slot_fill --> clarify : 缺失必填参数 → 追问
    slot_fill --> execute : 参数完整

    clarify --> [*] : 等待用户回复
    clarify --> execute : 追问轮次 ≤ 3

    execute --> synthesize : 有子任务 (complex)
    execute --> answer : 单任务 (simple)

    answer --> [*]
    synthesize --> [*]
    degrade --> [*]
    general_reply --> [*]

    note right of context_resolve : Flash 模型
        判断 turn_type
        改写 query
    note right of intent_parse : Flash 模型
        simple / complex
        ambiguous / general
    note right of slot_fill : 主模型
        根据 input_schema 动态提取
        _merge_params 参数合并
    note right of execute : httpx 并行调用
        响应归一化
        API 缓存
        保存 intent_tracker
```

## 三、Agent Pipeline 详细流程图

```mermaid
flowchart TD
    Start(["用户发送消息"]) --> CR

    subgraph CR["① context_resolve - 上下文分析"]
        CR1["加载 Redis 历史 + intent_tracker"]
        CR2{"有上一轮 tracker?"}
        CR3["直接判定 new_topic"]
        CR4["Flash LLM 判断 turn_type"]
        CR5{"turn_type?"}
        CR6["new_topic: 不改写"]
        CR7["非 new_topic 类型"]
        CR8["Flash LLM 改写 query"]
        CR9["预填 matched_api + prev_api_params"]

        CR1 --> CR2
        CR2 -->|"否"| CR3
        CR2 -->|"是"| CR4
        CR4 --> CR5
        CR5 -->|"new_topic"| CR6
        CR5 -->|"其他"| CR7
        CR7 --> CR8
        CR8 --> CR9
    end

    CR3 --> IP
    CR6 --> IP
    CR7 --> ROUTE_DECIDE{"路由决策"}
    ROUTE_DECIDE -->|"param_refinement / correction"| SF
    ROUTE_DECIDE -->|"new_topic / follow_up"| IP

    subgraph IP["② intent_parse - 意图分类"]
        IP1["Flash LLM 分类"]
        IP2["intent 结果"]
        IP1 --> IP2
    end

    IP2 -->|"general"| GR["general_reply"]
    IP2 -->|"ambiguous"| CL1["clarify"]
    IP2 -->|"complex"| DC
    IP2 -->|"simple"| RT

    subgraph DC["③ decompose - 复杂查询拆解"]
        DC1["LLM 拆解为 2-3 个子任务"]
        DC2["每个子任务: query + api_hint"]
        DC1 --> DC2
    end
    DC --> RT

    subgraph RT["④ route - RAG 路由"]
        RT1["resolved_query 转 Embedding"]
        RT2["Milvus 混合搜索: Dense+BM25"]
        RT3["category_hint 过滤"]
        RT4{"confidence?"}
        RT5["返回 matched_api + score"]

        RT1 --> RT2 --> RT3 --> RT4
        RT4 -->|"low"| DG
        RT4 -->|"medium+/high"| RT5
    end

    RT5 --> SF

    subgraph SF["⑤ slot_fill - 动态槽位提取"]
        SF1["从 MySQL 加载 API input_schema"]
        SF2["LLM 根据 schema 提取参数"]
        SF3["_merge_params 合并参数"]
        SF4{"有缺失必填参数?"}

        SF1 --> SF2 --> SF3 --> SF4
        SF4 -->|"是"| CL2
        SF4 -->|"否"| EX
    end

    CL2["clarify 追问用户"] -.->|"用户回复"| Start

    subgraph EX["⑥ execute - API 执行"]
        EX1{"简单 or 复杂?"}
        EX2["单个 API 调用"]
        EX3["asyncio.gather 并行调用"]
        EX4["响应归一化 + 缓存"]
        EX5["保存 intent_tracker"]

        EX1 -->|"简单"| EX2
        EX1 -->|"复杂"| EX3
        EX2 --> EX4
        EX3 --> EX4
        EX4 --> EX5
    end

    EX5 --> ANSWER["answer: 单API生成回答"]
    EX5 --> SYNTH["synthesize: 多API综合分析"]

    ANSWER --> End(["SSE 流式返回前端"])
    SYNTH --> End
    GR --> End
    DG["degrade: 低置信度降级"] --> End
    CL1 --> End
```

## 四、数据流转图

```mermaid
flowchart LR
    subgraph Input["用户输入"]
        UQ["user_query<br/>conversation_id"]
    end

    subgraph State["AgentState (TypedDict)"]
        direction TB
        S1["turn_type / resolved_query"]
        S2["intent"]
        S3["matched_api / rag_score"]
        S4["api_params"]
        S5["api_responses"]
        S6["answer"]
    end

    subgraph Redis_Data["Redis 数据"]
        H["history:{id}<br/>最近10条消息"]
        IT["intent_tracker:{id}<br/>跨轮上下文"]
        LC["last_ctx:{id}<br/>上一轮API参数"]
        CC["clarify_count:{id}<br/>追问计数"]
        CK["cache:api:{id}:{hash}<br/>API缓存 5min"]
        LK["lock:conv:{id}<br/>会话锁 120s"]
    end

    subgraph MySQL_Data["MySQL 表"]
        AR["api_registry<br/>id / endpoint / input_schema<br/>description / category"]
        BC["bad_cases<br/>低置信度查询记录"]
    end

    subgraph Milvus_Data["Milvus Collection: api_docs"]
        DV["embedding (1024d)<br/>稠密向量"]
        SV["sparse_embedding<br/>BM25 自动生成"]
        META["api_id / api_name / category"]
    end

    subgraph Output["输出"]
        SSE["SSE EventStream<br/>thinking → done"]
    end

    Input --> State
    State --> Redis_Data
    State --> MySQL_Data
    State --> Milvus_Data
    State --> Output

    Redis_Data -->|"context_resolve 读取"| State
    MySQL_Data -->|"slot_fill 加载 schema"| State
    MySQL_Data -->|"execute 加载 endpoint"| State
    Milvus_Data -->|"route 混合检索"| State
```

## 五、多轮对话上下文系统

```mermaid
sequenceDiagram
    participant U as 用户
    participant CR as context_resolve
    participant IP as intent_parse
    participant RT as route
    participant SF as slot_fill
    participant EX as execute
    participant RD as Redis

    Note over U,RD: 第 1 轮: "查华东区域合同"
    U->>CR: user_query="查华东区域合同"
    CR->>RD: get_intent_tracker() → 空
    CR-->>CR: turn_type = new_topic
    CR->>IP: resolved_query="查华东区域合同"
    IP-->>IP: intent = simple
    IP->>RT: route
    RT-->>RT: matched_api = "contract_list"
    RT->>SF: slot_fill
    SF-->>SF: params = {region: "华东"}
    SF->>EX: execute
    EX->>RD: save_intent_tracker({state:"executed", matched_api:"contract_list", api_params:{region:"华东"}, ...})
    EX->>RD: save_last_context({matched_api, api_params, endpoint})
    EX-->>U: SSE: 华东区域合同数据

    Note over U,RD: 第 2 轮: "换成西南的"
    U->>CR: user_query="换成西南的"
    CR->>RD: get_intent_tracker() → {matched_api:"contract_list", api_params:{region:"华东"}, ...}
    CR-->>CR: Flash LLM → turn_type = param_refinement
    CR->>CR: _rewrite_query() → resolved_query="查询西南区域的合同"
    CR-->>SF: 短路! matched_api="contract_list", prev_api_params={region:"华东"}
    Note over CR,SF: 跳过 intent_parse + route
    SF-->>SF: 提取 {region:"西南"}, _merge_params → {region:"西南"}
    SF->>EX: execute (参数完整)
    EX->>RD: save_intent_tracker({api_params:{region:"西南"}, ...})
    EX-->>U: SSE: 西南区域合同数据
```

## 六、Milvus 混合检索流程

```mermaid
flowchart LR
    Q["用户查询文本"] --> EMB["Embedding 模型<br/>text-embedding-v4"]
    Q --> BM25["原始文本"]

    EMB -->|"1024d 向量"| DENSE["Dense ANN<br/>COSINE / nprobe=16"]
    BM25 -->|"分词"| SPARSE["BM25 Sparse<br/>Milvus Function 自动生成"]

    DENSE -->|"权重 0.7"| RRF["WeightedRanker<br/>RRF 融合排序"]
    SPARSE -->|"权重 0.3"| RRF

    CF{"category_filter?"} -->|"有"| EXPR["expr: category==sales<br/>Milvus 表达式过滤"]
    CF -->|"无"| EXPR2["无过滤"]
    EXPR --> RRF
    EXPR2 --> RRF

    RRF --> TOP["Top-K 结果<br/>api_id / api_name / score / category"]

    TOP --> CONF{"置信度映射"}
    CONF -->|"score >= 0.5"| HIGH["high"]
    CONF -->|"0.3 ~ 0.5"| MED["medium"]
    CONF -->|"score < 0.3"| LOW["low - degrade"]
```

## 七、SSE 流式推送机制

```mermaid
sequenceDiagram
    participant FE as Vue 前端
    participant API as POST /api/chat
    participant G as agent_graph.astream()
    participant N as LangGraph 节点

    FE->>API: fetch POST {message, conversation_id}<br/>ReadableStream 异步迭代
    API->>RD: acquire_lock(conversation_id)

    loop 每个节点更新
        G->>N: 执行节点
        N-->>G: node_output
        G-->>API: {node_name: node_output}
        API-->>FE: SSE event: thinking<br/>data: {node, label, safe_output}
    end

    API->>RD: append_history("assistant", final_answer)
    API-->>FE: SSE event: done
    API->>RD: release_lock(conversation_id)

    Note over FE: 前端 NODE_LABELS 映射:<br/>context_resolve → "分析上下文"<br/>intent_parse → "理解您的问题"<br/>route → "匹配数据源"<br/>slot_fill → "分析查询条件"<br/>execute → "获取数据"<br/>answer → "生成回答"
```

## 八、LLM 模型调用分布

```mermaid
graph TB
    subgraph Main["主模型 (LLM_*)<br/>复杂推理"]
        M1["decompose — 查询拆解"]
        M2["slot_fill — 参数提取"]
        M3["answer — 回答生成"]
        M4["synthesize — 多维度汇总"]
    end

    subgraph Flash["Flash 模型 (LLM_FLASH_*)<br/>轻量任务 / 低延迟"]
        F1["context_resolve — turn_type 判断"]
        F2["context_resolve — query 改写"]
        F3["intent_parse — 意图分类"]
    end

    subgraph Embedding["Embedding (EMBEDDING_*)<br/>文本向量化"]
        E1["retrieval — 查询向量化"]
        E2["api_registry — 文档向量化"]
    end

    style Main fill:#e3f2fd,stroke:#1565c0
    style Flash fill:#e8f5e9,stroke:#2e7d32
    style Embedding fill:#fff3e0,stroke:#e65100
```

## 九、Redis Key 设计

```mermaid
graph LR
    subgraph Redis_Keys["Redis Key 设计"]
        H["history:{conversation_id}<br/>LIST, TTL=3600s<br/>最近10条消息"]
        IT["intent_tracker:{conversation_id}<br/>STRING(JSON), TTL=3600s<br/>current_intent / matched_api /<br/>api_params / state / original_query"]
        LC["last_ctx:{conversation_id}<br/>STRING(JSON), TTL=3600s<br/>matched_api / api_params / endpoint"]
        CC["clarify_count:{conversation_id}<br/>STRING(int), TTL=3600s<br/>追问计数 ≤3 轮"]
        CK["cache:api:{api_id}:{md5(params)}<br/>STRING(JSON), TTL=300s<br/>API 响应缓存"]
        LK["lock:conv:{conversation_id}<br/>STRING, TTL=120s, NX<br/>会话级并发锁"]
        SL["slots:{conversation_id}<br/>STRING(JSON), TTL=3600s<br/>槽位快照"]
    end

    style Redis_Keys fill:#fce4ec,stroke:#c62828
```

## 十、三层安全防护

```mermaid
flowchart TD
    REQ["HTTP 请求"] --> CORS_CHECK{"CORS<br/>Origin 匹配？"}
    CORS_CHECK -->|"否"| REJECT1["403 Forbidden"]
    CORS_CHECK -->|"是"| AUTH_CHECK{"公开路径？<br/>/health /docs /redoc"}
    AUTH_CHECK -->|"是"| PASS["放行"]
    AUTH_CHECK -->|"否"| API_KEY{"X-API-Key<br/>认证校验"}
    API_KEY -->|"API_KEY 为空"| PASS
    API_KEY -->|"Key 不匹配"| REJECT2["401 Unauthorized"]
    API_KEY -->|"Key 匹配"| PASS

    PASS --> ROUTER["路由处理"]

    ROUTER --> MILVUS_CHECK{"Milvus 查询"}
    MILVUS_CHECK -->|"api_id / category_filter"| VALIDATE["正则校验<br/>[a-zA-Z0-9_-]+"]
    VALIDATE -->|"非法"| REJECT3["ValueError"]
    VALIDATE -->|"合法"| MILVUS_EXEC["安全执行"]

    ROUTER --> XSS_CHECK{"前端渲染"}
    XSS_CHECK -->|"markdown-it"| MD_CFG["html: false<br/>链接协议白名单<br/>rel=noopener noreferrer"]
    XSS_CHECK -->|"ECharts"| CHART_CFG["sanitizeChartConfig<br/>递归清除 function 类型"]
```

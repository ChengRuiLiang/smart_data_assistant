# Smart Data Assistant

AI 驱动的智能数据查询与分析平台。本项目定位为 **Agent 编排层**，不持有业务数据，核心职责是：接收用户的自然语言查询，通过 RAG 检索匹配最合适的业务 API，动态提取参数，调用外部 API 获取数据，最终生成自然语言回答并通过 SSE 流式返回。

## 架构概览

```
┌─────────────────────────────────────────────────────────────┐
│                     Client (Vue 3)                           │
│              Chat · API Registry · RAG Search                │
└────────────────────────┬────────────────────────────────────┘
                         │ SSE 流式输出
┌────────────────────────▼────────────────────────────────────┐
│                   FastAPI Application                        │
│                                                              │
│  ┌────────────────────────────────────────────────────────┐  │
│  │                  LangGraph Agent                        │  │
│  │                                                        │  │
│  │  上下文分析 → 意图解析 → RAG路由 → 槽位填充 → API执行    │  │
│  │       ↑                                    ↓           │  │
│  │       └──── 多轮追问 / 参数继承 ←──────────┘           │  │
│  └────────────────────────────────────────────────────────┘  │
│                                                              │
│  ┌──────────┐  ┌──────────┐  ┌──────────┐  ┌────────────┐  │
│  │  Milvus  │  │  MySQL   │  │  Redis   │  │ LLM / Embed │  │
│  │ 向量检索  │  │ 元数据   │  │ 缓存/会话 │  │ (兼容OpenAI)│  │
│  └──────────┘  └──────────┘  └──────────┘  └────────────┘  │
└──────────────────────────────────────────────────────────────┘
```

**核心流程**：用户提问 → 上下文分析（指代消解、省略补全）→ 意图分类 → RAG 混合检索（BM25 + 向量）匹配业务 API → 根据 API Schema 动态提取参数 → 调用外部 API → 生成自然语言回答

## 技术栈

| 层级 | 技术 |
|------|------|
| 后端框架 | FastAPI + uvicorn |
| Agent 编排 | LangGraph (11 节点状态图) |
| LLM | OpenAI 兼容接口 (主模型 / Flash 模型 / Embedding 模型) |
| 向量数据库 | Milvus (1024d dense + BM25 sparse，混合检索 + RRF 融合) |
| 关系数据库 | MySQL (SQLAlchemy + aiomysql，异步) |
| 缓存/会话 | Redis (会话状态、追问计数、查询缓存、分布式锁) |
| HTTP 客户端 | httpx (模块级连接池复用) |
| 流式输出 | sse-starlette |
| 前端 | Vue 3 + TypeScript + Vite + Element Plus + ECharts |

## 快速开始

### 环境要求

- Python ≥ 3.13
- Node.js ≥ 18
- MySQL 8.0+
- Redis 7.0+
- Milvus 2.5+

### 1. 安装后端依赖

```bash
# 安装生产依赖
uv sync

# 安装测试依赖（运行测试时需要）
uv sync --extra test
```

### 2. 配置环境变量

```bash
cp .env.example .env
```

编辑 `.env`，填写以下必填配置：

- `MYSQL_*` — MySQL 连接信息
- `REDIS_*` — Redis 连接信息
- `MILVUS_*` — Milvus 连接信息
- `LLM_API_KEY` / `LLM_BASE_URL` / `LLM_MODEL` — 主模型配置
- `LLM_FLASH_*` — Flash 模型（留空回退到主模型）
- `EMBEDDING_*` — Embedding 模型（留空回退到主模型）

### 3. 初始化

```bash
# 初始化 Milvus 向量集合
uv run python scripts/init_milvus.py

# 注册业务 API 到注册中心
uv run python scripts/register_market_apis.py
```

### 4. 启动

```bash
# 启动后端 (0.0.0.0:8000)
uv run python main.py

# 启动前端开发服务器 (localhost:3000)
cd frontend && npm install && npm run dev
```

### 5. 运行测试

```bash
# 全部测试（需要真实基础设施连接）
uv run pytest

# 单个测试文件
uv run pytest tests/test_api_registry.py

# 按关键字过滤
uv run pytest -k "test_name"
```

## 项目结构

```
smart_data_assistant/
├── app/
│   ├── main.py                  # FastAPI 应用工厂，lifespan 管理
│   ├── config.py                # pydantic-settings 配置加载
│   ├── deps.py                  # FastAPI 依赖注入
│   ├── schemas.py               # Pydantic 请求/响应模型
│   ├── infra/                   # 基础设施层
│   │   ├── database.py          # MySQL 异步引擎（懒加载 + 双重检查锁）
│   │   ├── redis.py             # Redis 异步客户端
│   │   ├── milvus.py            # Milvus 连接管理
│   │   └── llm.py               # LLM 客户端（三模型：主/Flash/Embedding）
│   ├── models/                  # SQLAlchemy ORM 模型
│   │   ├── api_registry.py      # API 注册表
│   │   ├── conversation.py      # 会话
│   │   ├── message.py           # 消息
│   │   └── bad_case.py          # Bad Case 记录
│   ├── agent/
│   │   ├── state.py             # AgentState 全局状态定义
│   │   ├── graph.py             # LangGraph 图构建与路由逻辑
│   │   └── nodes/               # 11 个处理节点
│   │       ├── context_resolve.py  # 上下文分析 + Query 改写
│   │       ├── intent_parse.py     # 意图分类
│   │       ├── decompose.py        # 复杂查询拆解
│   │       ├── route.py            # RAG 路由匹配
│   │       ├── slot_fill.py        # 动态槽位提取
│   │       ├── clarify.py          # 参数追问
│   │       ├── execute.py          # API 调用执行
│   │       ├── answer.py           # 回答生成
│   │       ├── synthesize.py       # 多结果合成
│   │       ├── degrade.py          # 降级回复
│   │       └── general_reply.py    # 通用闲聊
│   ├── routers/
│   │   ├── chat.py              # SSE 流式对话端点
│   │   ├── api_registry.py      # API 注册 CRUD + RAG 检索
│   │   └── internal/            # 内部业务 API 桩（开发用）
│   └── services/
│       ├── api_registry.py      # API 注册业务逻辑
│       ├── retrieval.py         # Milvus 混合检索服务
│       ├── session.py           # Redis 会话管理
│       ├── cache.py             # API 响应缓存
│       └── bad_case.py          # Bad Case 记录服务
├── frontend/                    # Vue 3 前端
├── scripts/
│   ├── init_milvus.py           # 初始化 Milvus 集合
│   ├── init_tables.sql          # SQL 建表脚本
│   └── register_market_apis.py  # 注册市场业务 API 桩
├── tests/
│   ├── conftest.py              # 测试配置与数据清理
│   └── test_api_registry.py     # API 注册集成测试
├── docs/                        # 设计文档
├── pyproject.toml
└── main.py                      # 启动入口
```

## API 端点

| 方法 | 路径 | 说明 |
|------|------|------|
| `POST` | `/api/chat` | SSE 流式对话 |
| `GET` | `/api/registry/apis` | 获取 API 列表 |
| `POST` | `/api/registry/apis` | 注册新 API |
| `PUT` | `/api/registry/apis/{api_id}` | 更新 API |
| `DELETE` | `/api/registry/apis/{api_id}` | 删除 API |
| `POST` | `/api/registry/rag/search` | RAG 检索测试 |
| `GET` | `/internal/sales/*` | 销售数据桩（开发用） |
| `GET` | `/internal/inventory/*` | 库存数据桩（开发用） |
| `GET` | `/internal/customer/*` | 客户数据桩（开发用） |
| `GET` | `/health` | 健康检查 |
| `GET` | `/docs` | Swagger API 文档 |

## 核心设计

### 先路由再提取参数

传统方案是先提取槽位再路由，但不同 API 的入参差异很大，固定的槽位字段无法覆盖。本项目先用 RAG 匹配到具体的 API，再根据该 API 的 `input_schema` 动态决定需要提取哪些参数。

### 多轮对话上下文

通过 Redis 维护 `intent_tracker:{conversation_id}`，支持参数继承和指代消解。例如用户说「换成西南」，系统自动将上一轮的 `{region: "华东"}` 替换为 `{region: "西南"}`，其他参数保持不变。

### 混合 RAG 检索

Milvus 同时使用 dense embedding (1024d, weight 0.7) 和 BM25 sparse (weight 0.3)，通过 RRF 融合排序，支持按业务分类过滤。

### 外部 API 契约

所有业务 API 需返回标准格式：

```json
{
  "data": { "records": [], "fields": [], "summary": "" },
  "visualization": {},
  "llm_hint": "",
  "followups": []
}
```

## License

Internal use.

# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

AI-driven data query and analysis platform. This project is an **agent layer** — it does not own business data or APIs. Its responsibilities are: (1) managing an API registry (metadata about external business APIs), (2) RAG-based retrieval to route user queries to the right external API via Milvus vector search, (3) LangGraph agent orchestration (context analysis, intent parsing, slot extraction, multi-turn clarification, execution, answer generation), and (4) calling external business APIs via httpx and streaming results back to users via SSE.

There is also a **Vue 3 frontend** in `frontend/` providing Chat (SSE streaming), API Registry CRUD, and RAG Search test pages.

## Commands

```bash
# Backend — install dependencies
uv sync

# Backend — install with test dependencies
uv sync --extra test

# Backend — run the application (starts uvicorn on 0.0.0.0:8000)
uv run python main.py

# Backend — initialize Milvus vector collection
uv run python scripts/init_milvus.py

# Backend — register market API stubs into api_registry
uv run python scripts/register_market_apis.py

# Backend — run all tests (integration tests against real MySQL/Redis/Milvus)
uv run pytest

# Backend — run a single test file
uv run pytest tests/test_api_registry.py

# Backend — run a single test by keyword
uv run pytest -k "test_create_api"

# Frontend — install dependencies
cd frontend && npm install

# Frontend — dev server (port 3000, proxies /api to localhost:8001)
cd frontend && npm run dev

# Frontend — build for production
cd frontend && npm run build

# Frontend — preview production build
cd frontend && npm run preview
```

## Architecture

### Agent Pipeline (LangGraph)

The core is a `StateGraph` defined in `app/agent/graph.py` with this flow:

```
ENTRY → context_resolve (对话类型判断 + query 改写)
          ├─ (param_refinement/correction) → slot_fill (短路，跳过 intent_parse + route)
          └─ (new_topic/follow_up) → intent_parse (意图分类: simple / complex / ambiguous / general)
                                        ├─ (general)    → general_reply → END
                                        ├─ (ambiguous)  → clarify → END
                                        ├─ (complex)    → decompose → route
                                        └─ (simple)     → route

route → (low confidence)   → degrade → END
      → (medium+/matched)  → slot_fill (根据API的input_schema动态提取参数)
                                  ├─ (缺失必填参数) → clarify → END (等用户补充)
                                  └─ (参数完整)     → execute
                                                        ├─ (has sub_tasks) → synthesize → END
                                                        └─ (no sub_tasks)  → answer → END
```

Key design: **先路由再提取参数**。槽位提取不是基于固定的字段列表，而是根据 RAG 匹配到的 API 的 `input_schema` 动态决定。这样不同 API 可以有完全不同的入参。

- `context_resolve` — 用 flash 模型判断对话类型（new_topic / follow_up / param_refinement / correction），对非新话题做 LLM query 改写（指代消解、省略补全）。param_refinement/correction 短路到 slot_fill 跳过意图分类和路由
- `intent_parse` — 轻量级 LLM 调用（使用 flash 模型）：意图分类（simple/complex/ambiguous/general），复用 context_resolve 已加载的 history
- `decompose` — LLM-based: breaks complex queries into 2-3 sub-tasks with validation
- `route` — hybrid RAG: 优先使用 `resolved_query`（改写后的查询），传递 `category_hint` 做 Milvus 分类过滤；Milvus BM25 sparse (weight 0.3) + dense vector (weight 0.7) with RRF fusion; confidence thresholds: ≥0.5 high, 0.3-0.5 medium, <0.3 low
- `slot_fill` — **核心设计**: 批量加载匹配 API 的 `input_schema`，LLM 根据 schema 动态提取参数；`_merge_params` 将新参数与上一轮参数合并；复杂意图使用 `asyncio.gather` 并行提取多子任务参数
- `clarify` — slot_fill 后必填参数缺失时追问用户，Redis 计数限 3 轮
- `degrade` — 低置信度/无匹配时的降级回复，记录 bad_cases
- `general_reply` — 处理 general/闲聊意图的回复节点
- `execute` — 通过 httpx 调用外部业务 API，支持 GET/POST 自动选择、多 API 并行调用、响应格式归一化、API 缓存；执行后保存 intent_tracker 到 Redis
- `synthesize` — 合并多个 API 调用结果，LLM 生成综合分析
- `answer` — 从单个 API 结果生成自然语言回答

Nodes use `with_structured_output(method="json_mode")` for reliable LLM output parsing, with fallback to manual `parse_llm_json()`.

### Multi-Turn Context System

跨轮对话上下文通过 Redis 中的 `intent_tracker:{conversation_id}` 维护，由三个节点读写：

- **context_resolve** 读取 tracker 判断 turn_type，读取历史对话
- **slot_fill** 追问时写入 tracker（state=`awaiting_params`）
- **execute** 执行后写入 tracker（state=`executed`，记录 matched_api、api_params、original_query）

参数继承流程：用户说 "换成西南" → context_resolve 判定为 param_refinement → 短路到 slot_fill → `_merge_params` 将 `{region: "西南"}` 与上一轮 `{region: "华东", year: "2026"}` 合并 → 执行时参数完整。

### Infrastructure

| Service | Purpose | Key Details |
|---------|---------|-------------|
| MySQL (async) | App metadata: conversations, messages, api_registry, bad_cases | SQLAlchemy + aiomysql, **lazy engine creation with threading.Lock**, tables auto-created in dev |
| Redis (async) | Session state, clarify counting, query cache, locks, cross-turn context | Key patterns: `history:{id}`, `clarify_count:{id}`, `cache:api:{api_id}:{hash}`, `lock:conv:{id}`, `last_ctx:{id}`, `intent_tracker:{id}` |
| Milvus | Vector search for API routing (RAG) | Collection `api_docs`, 1024d dense embeddings + BM25 sparse (via Milvus Function auto-generating `sparse_embedding`), hybrid search with RRF ranking, COSINE metric, optional `category` filter |
| OpenAI-compatible LLM | Agent reasoning + embeddings | Three independent model configs (main/flash/embedding), each with own `api_key` + `base_url`; Dashscope/Alibaba Cloud compatible |
| External business APIs | Data sources owned by other services | Called via httpx from the `execute` node; module-level `AsyncClient` for TCP reuse; endpoints registered in `api_registry` table |

### LLM Model Configuration

Three models, each with independent `api_key` and `base_url` (flash/embedding 未配置时回退到主模型):

| Model | Config Prefix | Used By | Purpose |
|-------|--------------|---------|---------|
| 主模型 | `LLM_*` | decompose, slot_fill, answer, synthesize | 复杂推理任务 |
| Flash 模型 | `LLM_FLASH_*` | context_resolve, intent_parse | 上下文分析、意图分类 |
| Embedding | `EMBEDDING_*` | retrieval, api_registry | 文本向量化 |

### Security

- **API Key 认证**: `ApiKeyMiddleware` 校验 `X-API-Key` 头，`API_KEY` 环境变量为空时不启用。公开路径（`/health`, `/docs`, `/redoc`, `/openapi.json`）免认证。
- **CORS**: `CORS_ORIGINS` 环境变量控制，逗号分隔。非 `*` 时启用 `allow_credentials`。
- **Milvus 注入防护**: `retrieval.py` 中 `_validate_api_id()` 和 `category_filter` 校验均用正则限制只允许字母数字和连字符。

### External Business API Contract

All external business APIs (owned by other services) must return this standardized format:
```json
{
  "data": { "records": [], "fields": [], "summary": "" },
  "visualization": {},
  "llm_hint": "",
  "followups": []
}
```

External APIs returning `Result<T>` format (`code/message/data/fieldDesc/total`) are automatically normalized by `execute.py`'s `_normalize_response()`.

The `/internal/*` endpoints in this repo are stubs for local development only — they simulate external APIs with hardcoded data. `execute.py` auto-selects GET vs POST based on URL pattern (`/api/market/` or non-localhost → POST).

### Health Check

`GET /health` returns actual infrastructure status:
```json
{"status": "ok"|"degraded", "redis": true|false, "milvus": true|false}
```
Redis/Milvus init failures are logged as warnings; the app starts in degraded mode rather than crashing.

### SSE Chat Streaming

`POST /api/chat` uses `sse-starlette` to stream LangGraph node events. Each node update is yielded as `{event: "thinking", node: name, data: output}`, followed by a `{event: "done"}` event.

### Frontend

Vue 3 + TypeScript + Vite + Element Plus + ECharts. Three routes (`/chat`, `/registry`, `/rag`), lazy-loaded. Uses Pinia for state, Axios for REST, and `fetch` + `ReadableStream` async generator for POST-based SSE (not EventSource, which only supports GET). Dev server proxies `/api` to `http://localhost:8001`.

### Key Files

- `app/main.py` — FastAPI app factory with lifespan (connects/disconnects MySQL, Redis, Milvus, httpx client), ApiKeyMiddleware, health endpoint
- `app/config.py` — All settings loaded from `.env` via pydantic-settings
- `app/deps.py` — FastAPI dependency injection providers (DB session, Redis, etc.)
- `app/schemas.py` — Pydantic request/response schemas shared across routers
- `app/agent/graph.py` — LangGraph graph construction (11 nodes, 6 conditional edges) and node routing logic
- `app/agent/state.py` — `AgentState` TypedDict (total=False) shared across all nodes; fields organized by pipeline stage
- `app/agent/nodes/utils.py` — Shared `parse_llm_json()` for LLM JSON extraction
- `app/agent/nodes/context_resolve.py` — 上下文分析节点（turn_type 判断 + query 改写）
- `app/agent/nodes/execute.py` — API 调用执行（httpx 模块级客户端 + 生命周期管理、响应归一化、缓存、intent_tracker 保存）
- `app/agent/nodes/slot_fill.py` — 动态槽位填充（批量 schema 加载、asyncio.gather 并行提取、_merge_params 参数合并）
- `app/infra/database.py` — MySQL async engine with lazy init and double-checked locking
- `app/infra/redis.py` — Redis async client init/close
- `app/infra/milvus.py` — Milvus connection management (connect/disconnect)
- `app/infra/llm.py` — Three cached LLM clients (main, flash, embedding) via `@lru_cache`
- `app/models/` — SQLAlchemy ORM models: `api_registry`, `conversation`, `message`, `bad_case`
- `app/routers/chat.py` — SSE streaming endpoint (`POST /api/chat`)
- `app/routers/api_registry.py` — API注册CRUD + RAG检索接口
- `app/routers/internal/` — Local dev stubs simulating external business APIs (sales, inventory, customer)
- `app/services/api_registry.py` — API注册业务逻辑（MySQL CRUD + 嵌入 + Milvus同步）
- `app/services/retrieval.py` — Milvus hybrid search (dense + BM25 sparse + RRF + category filter)
- `app/services/session.py` — Redis slot/history/lock/context/intent_tracker management
- `app/services/bad_case.py` — Bad case recording to MySQL for routing failures
- `app/services/cache.py` — API response caching (MD5 key, 5min TTL)
- `tests/conftest.py` — Test fixtures: session-scoped infrastructure lifecycle, HTTP client, per-test data cleanup via `track_api_id()`
- `scripts/init_milvus.py` — Initializes Milvus vector collection (1024d dense + BM25 Function)
- `scripts/init_tables.sql` — SQL table initialization script
- `scripts/register_market_apis.py` — Registers market/业务 API stubs into api_registry
- `ArchitectureDesign.txt` — Detailed Chinese-language architecture design document

## Important Implementation Details

### Lazy Database Engine (`app/infra/database.py`)

Engine and session factory are created lazily via `_ensure_engine()` with double-checked locking (`threading.Lock`). This avoids the "Task got Future attached to a different loop" error when SQLAlchemy engines are created at import time in a different event loop than the running async loop. Do NOT change this to eager initialization.

### Embedding API (`app/infra/llm.py`)

`get_embeddings()` sets `tiktoken_enabled=False` and `check_embedding_ctx_length=False`. This is required because Dashscope and similar OpenAI-compatible APIs expect raw text input, not token IDs. Do NOT remove these flags.

### Dashscope json_mode Requirement

All system prompts used with `with_structured_output(method="json_mode")` must contain the word "json" somewhere. Dashscope/Qwen APIs return 400 errors if this word is absent. Current prompts include "请以 json 格式返回。" at the end.

### httpx Client Lifecycle (`app/agent/nodes/execute.py`)

A module-level `httpx.AsyncClient` is reused across all API calls for TCP connection pooling. `close_client()` is called during app shutdown via `lifespan`. Do NOT create per-request clients.

### Qwen Structured Output Quirk (`app/agent/nodes/slot_fill.py`)

`SlotFillResult` uses `model_config = ConfigDict(extra="allow")` because Qwen models tend to flatten extracted params to the top level instead of nesting under a `params` key. The extraction code handles both flat and nested formats.

### Cross-Turn Context Inheritance

Two mechanisms work together:
1. **intent_tracker** (`Redis intent_tracker:{id}`): Saved by execute/slot_fill, read by context_resolve. Tracks current_intent, matched_api, api_params, state (idle/awaiting_params/executed), original_query, category_hint
2. **last_ctx** (`Redis last_ctx:{id}`): Saved by execute, read by slot_fill for backward compatibility. Contains matched_api, api_params, endpoint

### Testing

All tests are **integration tests against real infrastructure** (MySQL, Redis, Milvus, embedding API) — no mocking. Uses `pytest-asyncio` with session-scoped event loop. Tests auto-create tables on session start and clean up test data after each test via `track_api_id()`. Requires `uv sync --extra test`.

## Configuration

All config is in `app/config.py` using pydantic-settings. Copy `.env.example` to `.env` and fill in credentials. Key groups:
- MySQL, Redis, Milvus — infrastructure connections
- `LLM_*` — main model (complex reasoning)
- `LLM_FLASH_*` — flash model (context analysis, intent classification; falls back to main model)
- `EMBEDDING_*` — embedding model (falls back to main model)
- `API_KEY` — API authentication (empty = disabled)
- `CORS_ORIGINS` — comma-separated allowed origins (default `*`)

## Implementation Status

All 11 agent nodes are fully implemented: `context_resolve`, `intent_parse`, `decompose`, `route`, `slot_fill`, `clarify`, `degrade`, `general_reply`, `execute`, `synthesize`, `answer`. Multi-turn context system (turn_type detection, query rewriting, parameter merging) is implemented. Frontend (Chat, Registry, RAG Search) is implemented. Infrastructure connections, security middleware, and health monitoring are in place.

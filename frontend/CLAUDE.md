# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Commands

```bash
npm install          # Install dependencies
npm run dev          # Dev server on port 3000, proxies /api → localhost:8001
npm run build        # Type-check (vue-tsc) then build
npm run preview      # Preview production build
```

No linter or test runner is configured.

## Architecture

Vue 3 + TypeScript + Vite + Element Plus + ECharts SPA. Three routes (`/chat`, `/registry`, `/rag`), lazy-loaded. `@` alias maps to `src/`.

### Layout & Routing

`App.vue` renders `MainLayout.vue` (left sidebar nav via Element Plus `el-menu` with `router` mode). Routes defined in `src/router/index.ts` — all three views are lazy-loaded via `() => import(...)`.

### SSE Chat Streaming

The chat feature uses POST-based SSE, not `EventSource` (which only supports GET). `src/api/event-stream.ts` implements a manual `fetch` + `ReadableStream` async generator that parses `data:` lines from the SSE response. The backend sends `{event: "thinking", node, data}` events for each LangGraph node, then `{event: "done"}`.

`ChatView.vue` consumes the generator with `for await (const event of events)` and dispatches events to the Pinia store. The event handler maps specific node names (`answer`, `synthesize`, `general_reply`, `clarify`) to store updates for content, structured data, and followup chips.

### API Layer

- `src/api/request.ts` — shared Axios instance (30s timeout), response interceptor shows `ElMessage.error` on failure
- `src/api/event-stream.ts` — SSE async generator (see above)
- `src/api/chat.ts`, `registry.ts`, `rag.ts` — thin wrappers, no business logic

### State Management

Two Pinia stores using Composition API (`defineStore` with setup function):

- `stores/chat.ts` — manages conversations map, streaming state, `AbortController` for cancellation. Provides `addUserMessage` / `addAssistantMessage` / `updateAnswer` / `addThinkingNode` / `setStructuredData` / `setFollowups` for real-time SSE-driven updates to the current assistant message.
- `stores/registry.ts` — pagination and filter params, wraps `listApis()` API call.

### Components

Organized by feature domain:

- `components/chat/` — `MessageBubble` (renders markdown via shared `MarkdownIt` instance with XSS protection against dangerous protocol links), `ThinkingProcess` (agent node progress), `StructuredData` (el-table + vue-echarts with sanitized chart config), `FollowupChips`, `ChatInput`, `MessageList`
- `components/registry/` — `ApiTable`, `ApiFormDialog` (create/edit), `ApiDetailDrawer`
- `components/rag/` — `SearchResults`

### ECharts Setup

`StructuredData.vue` uses tree-shaking imports from `echarts/core` (Bar, Line, Pie charts + Grid, Tooltip, Legend, Title + CanvasRenderer). Chart configs from the backend are recursively sanitized to strip functions before rendering.

### Type Definitions

`src/types/` mirrors backend schemas: `chat.ts` (ChatEvent, Message, Conversation, StructuredData, ThinkingNode), `registry.ts` (ApiRegistry CRUD types, paginated list), `rag.ts` (search request/response).

### Vite Plugins

`unplugin-auto-import` and `unplugin-vue-components` with `ElementPlusResolver` — Element Plus components and Vue/VueRouter/Pinia APIs are auto-imported, no manual import statements needed in SFCs.

## Implementation Details

### Markdown Rendering Security

`MessageBubble.vue` creates a module-level `MarkdownIt` instance with `html: false`. A custom `link_open` rule blocks `javascript:`, `data:`, and `vbscript:` protocol links and adds `rel="noopener noreferrer"` to all links.

### Chart Config Sanitization

`StructuredData.vue` recursively strips function values from `chart_config` before passing to ECharts. This prevents code injection from backend-sourced chart configurations.

### Backend Proxy

Dev server proxies `/api` to `http://localhost:8001` (not 8000 — the app factory runs on 8001 in dev). The backend API prefix is `/api/registry` for CRUD and `/api/chat` for SSE streaming.

### No Authentication in Frontend

The frontend does not send `X-API-Key`. If backend `API_KEY` env is set, requests will fail — an API key header would need to be added to `src/api/request.ts`.

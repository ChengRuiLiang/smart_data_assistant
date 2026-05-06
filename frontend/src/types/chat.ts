/** SSE 事件类型 */
export type ChatEventType = 'thinking' | 'done' | 'error'

/** SSE 推送的单个事件 */
export interface ChatEvent {
  event: ChatEventType
  node: string | null
  data: unknown
}

/** Agent 节点思考过程 */
export interface ThinkingNode {
  name: string
  label: string
  data?: Record<string, unknown>
}

/** 结构化数据（来自 API 响应） */
export interface StructuredData {
  records: Record<string, unknown>[]
  fields: { name: string; label: string; type: string; unit?: string }[]
  chart_type?: string
  chart_config?: Record<string, unknown>
  narrative?: string
}

/** 单条聊天消息 */
export interface Message {
  id: string
  role: 'user' | 'assistant'
  content: string
  timestamp: number
  thinkingNodes: ThinkingNode[]
  structuredData?: StructuredData
  followups: string[]
  isStreaming?: boolean
}

/** 会话 */
export interface Conversation {
  id: string
  title: string
  messages: Message[]
  createdAt: number
}

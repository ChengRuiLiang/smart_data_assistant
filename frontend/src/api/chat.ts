import { streamSSE } from './event-stream'
import type { ChatEvent } from '@/types/chat'

export interface ChatParams {
  conversation_id: string
  user_id: string
  message: string
}

/** 发送对话消息，返回 SSE 事件流 */
export function sendMessage(
  params: ChatParams,
  signal?: AbortSignal,
): AsyncGenerator<ChatEvent> {
  return streamSSE('/api/chat', params, signal)
}

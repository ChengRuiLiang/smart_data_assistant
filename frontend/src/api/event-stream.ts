import type { ChatEvent } from '@/types/chat'

/**
 * POST SSE 流解析器（async generator）
 * 浏览器 EventSource 仅支持 GET，对话接口使用 POST + SSE，需手动解析
 */
export async function* streamSSE(
  url: string,
  body: object,
  signal?: AbortSignal,
): AsyncGenerator<ChatEvent> {
  const res = await fetch(url, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
    signal,
  })

  if (!res.ok) {
    throw new Error(`HTTP ${res.status}: ${res.statusText}`)
  }

  const reader = res.body!.getReader()
  const decoder = new TextDecoder()
  let buffer = ''

  try {
    while (true) {
      const { done, value } = await reader.read()
      if (done) break

      buffer += decoder.decode(value, { stream: true })
      const lines = buffer.split('\n')
      buffer = lines.pop()! // 保留未完整的行

      for (const line of lines) {
        if (line.startsWith('data:')) {
          const data = line.slice(5).trim()
          if (data) {
            try {
              yield JSON.parse(data) as ChatEvent
            } catch {
              // 忽略非 JSON 数据行
            }
          }
        }
      }
    }
  } finally {
    reader.releaseLock()
  }
}

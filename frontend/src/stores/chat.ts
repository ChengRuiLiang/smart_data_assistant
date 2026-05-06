import { defineStore } from 'pinia'
import { computed, ref } from 'vue'
import type { Conversation, Message, ThinkingNode, StructuredData } from '@/types/chat'

export const useChatStore = defineStore('chat', () => {
  const conversations = ref<Map<string, Conversation>>(new Map())
  const currentId = ref('')
  const isStreaming = ref(false)
  let abortController: AbortController | null = null

  /** 当前会话 */
  const current = computed(() => conversations.value.get(currentId.value))

  /** 当前会话的消息列表 */
  const messages = computed(() => current.value?.messages ?? [])

  /** 创建新会话 */
  function createConversation() {
    const id = crypto.randomUUID()
    const conv: Conversation = {
      id,
      title: '新对话',
      messages: [],
      createdAt: Date.now(),
    }
    conversations.value.set(id, conv)
    currentId.value = id
    return id
  }

  /** 切换会话 */
  function switchTo(id: string) {
    if (conversations.value.has(id)) {
      currentId.value = id
    }
  }

  /** 添加用户消息 */
  function addUserMessage(content: string) {
    if (!current.value) createConversation()
    const msg: Message = {
      id: crypto.randomUUID(),
      role: 'user',
      content,
      timestamp: Date.now(),
      thinkingNodes: [],
      followups: [],
    }
    current.value!.messages.push(msg)
    // 用第一条消息作为会话标题
    if (current.value!.messages.length === 1) {
      current.value!.title = content.slice(0, 20)
    }
  }

  /** 添加助手消息（流式占位） */
  function addAssistantMessage(): Message {
    const msg: Message = {
      id: crypto.randomUUID(),
      role: 'assistant',
      content: '',
      timestamp: Date.now(),
      thinkingNodes: [],
      followups: [],
      isStreaming: true,
    }
    current.value!.messages.push(msg)
    return msg
  }

  /** 获取最后一条助手消息 */
  function getLastAssistant(): Message | undefined {
    const msgs = current.value?.messages ?? []
    for (let i = msgs.length - 1; i >= 0; i--) {
      if (msgs[i].role === 'assistant') return msgs[i]
    }
    return undefined
  }

  /** 更新思考节点 */
  function addThinkingNode(node: ThinkingNode) {
    const msg = getLastAssistant()
    if (msg) msg.thinkingNodes.push(node)
  }

  /** 更新回答内容 */
  function updateAnswer(content: string) {
    const msg = getLastAssistant()
    if (msg) msg.content = content
  }

  /** 设置结构化数据 */
  function setStructuredData(data: StructuredData) {
    const msg = getLastAssistant()
    if (msg) msg.structuredData = data
  }

  /** 设置追问建议 */
  function setFollowups(followups: string[]) {
    const msg = getLastAssistant()
    if (msg) msg.followups = followups
  }

  /** 结束流式 */
  function finishStreaming() {
    const msg = getLastAssistant()
    if (msg) msg.isStreaming = false
    isStreaming.value = false
  }

  /** 开始流式 */
  function startStreaming() {
    isStreaming.value = true
    abortController = new AbortController()
  }

  /** 停止流式 */
  function stopStreaming() {
    abortController?.abort()
    abortController = null
    finishStreaming()
  }

  /** 获取 AbortSignal */
  function getSignal() {
    return abortController?.signal
  }

  return {
    conversations,
    currentId,
    current,
    messages,
    isStreaming,
    createConversation,
    switchTo,
    addUserMessage,
    addAssistantMessage,
    addThinkingNode,
    updateAnswer,
    setStructuredData,
    setFollowups,
    finishStreaming,
    startStreaming,
    stopStreaming,
    getSignal,
  }
})

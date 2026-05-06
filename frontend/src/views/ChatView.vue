<template>
  <div class="chat-page">
    <!-- 会话历史侧栏 -->
    <div class="conversation-sidebar">
      <el-button type="primary" style="width: 100%; margin-bottom: 12px" @click="handleNewChat">
        <el-icon><Plus /></el-icon> 新对话
      </el-button>
      <div class="conv-list">
        <div
          v-for="conv in sortedConversations"
          :key="conv.id"
          class="conv-item"
          :class="{ active: conv.id === store.currentId }"
          @click="store.switchTo(conv.id)"
        >
          <span class="conv-title">{{ conv.title }}</span>
          <span class="conv-time">{{ formatTime(conv.createdAt) }}</span>
        </div>
      </div>
    </div>

    <!-- 聊天主区域 -->
    <div class="chat-main">
      <div class="chat-header">
        <h3>{{ store.current?.title || '智能对话' }}</h3>
      </div>
      <MessageList :messages="store.messages" @followup="handleSend" />
      <ChatInput :streaming="store.isStreaming" @send="handleSend" @stop="store.stopStreaming()" />
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted } from 'vue'
import { Plus } from '@element-plus/icons-vue'
import { useChatStore } from '@/stores/chat'
import { sendMessage } from '@/api/chat'
import MessageList from '@/components/chat/MessageList.vue'
import ChatInput from '@/components/chat/ChatInput.vue'
import type { ChatEvent } from '@/types/chat'

const store = useChatStore()

const sortedConversations = computed(() => {
  return [...store.conversations.values()].sort((a, b) => b.createdAt - a.createdAt)
})

onMounted(() => {
  if (!store.current) store.createConversation()
})

function handleNewChat() {
  store.createConversation()
}

async function handleSend(text: string) {
  if (store.isStreaming) return

  if (!store.current) store.createConversation()
  store.addUserMessage(text)
  store.addAssistantMessage()
  store.startStreaming()

  try {
    const events = sendMessage(
      {
        conversation_id: store.currentId,
        user_id: 'frontend-user',
        message: text,
      },
      store.getSignal(),
    )

    for await (const event of events) {
      handleEvent(event)
    }
  } catch (err: unknown) {
    if ((err as Error).name === 'AbortError') {
      // 用户主动停止
    } else {
      store.updateAnswer(`请求出错: ${(err as Error).message}`)
    }
  } finally {
    store.finishStreaming()
  }
}

function handleEvent(event: ChatEvent) {
  const data = event.data as Record<string, unknown>

  switch (event.event) {
    case 'thinking': {
      const node = event.node!
      // 某些节点包含关键字段，提取出来
      if (node === 'answer' && typeof data === 'object' && data) {
        if (data.answer) store.updateAnswer(data.answer as string)
        if (data.followups) store.setFollowups(data.followups as string[])
        if (data.structured_data) {
          store.setStructuredData(data.structured_data as never)
        }
      } else if (node === 'synthesize' && typeof data === 'object' && data) {
        if (data.answer) store.updateAnswer(data.answer as string)
        if (data.followups) store.setFollowups(data.followups as string[])
        if (data.structured_data) {
          store.setStructuredData(data.structured_data as never)
        }
      } else if (node === 'general_reply' && typeof data === 'object' && data) {
        if (data.answer) store.updateAnswer(data.answer as string)
      } else if (node === 'clarify' && typeof data === 'object' && data) {
        if (data.clarification_question) {
          store.updateAnswer(data.clarification_question as string)
        }
      }
      store.addThinkingNode({
        name: node,
        label: node,
        data: typeof data === 'object' ? data as Record<string, unknown> : undefined,
      })
      break
    }
    case 'done':
      store.finishStreaming()
      break
    case 'error':
      store.updateAnswer(`错误: ${data}`)
      store.finishStreaming()
      break
  }
}

function formatTime(ts: number) {
  return new Date(ts).toLocaleTimeString('zh-CN', { hour: '2-digit', minute: '2-digit' })
}
</script>

<style scoped>
.chat-page {
  display: flex;
  height: 100%;
}
.conversation-sidebar {
  width: 240px;
  background: #fff;
  border-right: 1px solid #ebeef5;
  padding: 12px;
  display: flex;
  flex-direction: column;
}
.conv-list {
  flex: 1;
  overflow-y: auto;
}
.conv-item {
  padding: 10px 12px;
  border-radius: 6px;
  cursor: pointer;
  margin-bottom: 4px;
  transition: background 0.2s;
}
.conv-item:hover {
  background: #f5f7fa;
}
.conv-item.active {
  background: #ecf5ff;
  color: #409eff;
}
.conv-title {
  display: block;
  font-size: 13px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.conv-time {
  font-size: 11px;
  color: #c0c4cc;
}
.chat-main {
  flex: 1;
  display: flex;
  flex-direction: column;
  min-width: 0;
}
.chat-header {
  padding: 14px 20px;
  background: #fff;
  border-bottom: 1px solid #ebeef5;
}
.chat-header h3 {
  font-size: 16px;
  font-weight: 500;
}
</style>

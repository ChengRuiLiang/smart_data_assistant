<template>
  <div class="message-list" ref="listRef">
    <div class="empty-state" v-if="messages.length === 0">
      <el-icon :size="48" color="#c0c4cc"><ChatDotRound /></el-icon>
      <p>开始新的对话</p>
      <p class="hint">输入问题，AI 将自动匹配合适的 API 查询数据并回答</p>
    </div>
    <MessageBubble
      v-for="msg in messages"
      :key="msg.id"
      :message="msg"
      @followup="$emit('followup', $event)"
    />
  </div>
</template>

<script setup lang="ts">
import { ref, watch, nextTick } from 'vue'
import { ChatDotRound } from '@element-plus/icons-vue'
import MessageBubble from './MessageBubble.vue'
import type { Message } from '@/types/chat'

const props = defineProps<{ messages: Message[] }>()
defineEmits<{ followup: [text: string] }>()

const listRef = ref<HTMLElement>()

watch(
  () => props.messages.length,
  () => {
    nextTick(() => {
      if (listRef.value) {
        listRef.value.scrollTop = listRef.value.scrollHeight
      }
    })
  },
)

// 流式内容变化时也滚动
watch(
  () => props.messages[props.messages.length - 1]?.content,
  () => {
    nextTick(() => {
      if (listRef.value) {
        listRef.value.scrollTop = listRef.value.scrollHeight
      }
    })
  },
)
</script>

<style scoped>
.message-list {
  flex: 1;
  overflow-y: auto;
  padding: 20px;
}
.empty-state {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  height: 100%;
  color: #c0c4cc;
}
.empty-state p {
  margin-top: 12px;
  font-size: 16px;
}
.empty-state .hint {
  font-size: 13px;
  margin-top: 4px;
}
</style>

<template>
  <div class="message-bubble" :class="[message.role]">
    <div class="avatar">
      <el-avatar :size="36" :style="{ background: message.role === 'user' ? '#409eff' : '#67c23a' }">
        {{ message.role === 'user' ? '我' : 'AI' }}
      </el-avatar>
    </div>
    <div class="bubble-body">
      <ThinkingProcess :nodes="message.thinkingNodes" />
      <div class="content" v-html="renderedContent" />
      <StructuredData v-if="message.structuredData" :data="message.structuredData" />
      <FollowupChips
        v-if="message.followups.length > 0 && !message.isStreaming"
        :followups="message.followups"
        @select="$emit('followup', $event)"
      />
      <div v-if="message.isStreaming && !message.content" class="typing-indicator">
        <span /><span /><span />
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import MarkdownIt from 'markdown-it'
import ThinkingProcess from './ThinkingProcess.vue'
import StructuredData from './StructuredData.vue'
import FollowupChips from './FollowupChips.vue'
import type { Message } from '@/types/chat'

const props = defineProps<{ message: Message }>()
defineEmits<{ followup: [text: string] }>()

// 模块级共享 MarkdownIt 实例，避免每个消息组件重复创建
const md = new MarkdownIt({ breaks: true, html: false, linkify: true })

// 禁止危险协议链接（javascript:, data:, vbscript:）
const DANGEROUS_PROTOCOLS = /^(javascript|data|vbscript):/i
const defaultRender =
  md.renderer.rules.link_open ||
  function (tokens, idx, options, _env, self) {
    return self.renderToken(tokens, idx, options)
  }

md.renderer.rules.link_open = function (tokens, idx, options, env, self) {
  const href = tokens[idx].attrGet('href')
  if (href && DANGEROUS_PROTOCOLS.test(href.trim())) {
    tokens[idx].attrSet('href', '#')
  }
  tokens[idx].attrSet('rel', 'noopener noreferrer')
  return defaultRender(tokens, idx, options, env, self)
}

const renderedContent = computed(() => {
  if (!props.message.content) return ''
  return md.render(props.message.content)
})
</script>

<style scoped>
.message-bubble {
  display: flex;
  gap: 12px;
  padding: 16px 0;
}
.message-bubble.user {
  flex-direction: row-reverse;
}
.message-bubble.user .bubble-body {
  background: #ecf5ff;
  border-color: #d9ecff;
}
.bubble-body {
  max-width: 70%;
  background: #fff;
  border: 1px solid #ebeef5;
  border-radius: 8px;
  padding: 12px 16px;
  min-width: 120px;
}
.content {
  font-size: 14px;
  line-height: 1.7;
  word-break: break-word;
}
.content :deep(p) {
  margin: 0 0 8px;
}
.content :deep(p:last-child) {
  margin-bottom: 0;
}
.content :deep(code) {
  background: #f5f7fa;
  padding: 2px 6px;
  border-radius: 3px;
  font-size: 13px;
}
.content :deep(pre) {
  background: #1e1e1e;
  color: #d4d4d4;
  padding: 12px;
  border-radius: 4px;
  overflow-x: auto;
}
.typing-indicator {
  display: flex;
  gap: 4px;
  padding: 4px 0;
}
.typing-indicator span {
  width: 6px;
  height: 6px;
  background: #c0c4cc;
  border-radius: 50%;
  animation: typing 1.2s infinite;
}
.typing-indicator span:nth-child(2) { animation-delay: 0.2s; }
.typing-indicator span:nth-child(3) { animation-delay: 0.4s; }
@keyframes typing {
  0%, 60%, 100% { transform: translateY(0); }
  30% { transform: translateY(-4px); }
}
</style>

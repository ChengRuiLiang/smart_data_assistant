<template>
  <div class="chat-input">
    <el-input
      v-model="text"
      type="textarea"
      :rows="1"
      :autosize="{ minRows: 1, maxRows: 4 }"
      placeholder="输入消息，按 Enter 发送..."
      resize="none"
      @keydown.enter.exact.prevent="handleSend"
    />
    <el-button
      v-if="!streaming"
      type="primary"
      :icon="Promotion"
      :disabled="!text.trim()"
      @click="handleSend"
    />
    <el-button
      v-else
      type="danger"
      :icon="VideoPause"
      @click="$emit('stop')"
    />
  </div>
</template>

<script setup lang="ts">
import { ref } from 'vue'
import { Promotion, VideoPause } from '@element-plus/icons-vue'

defineProps<{ streaming: boolean }>()
const emit = defineEmits<{ send: [text: string]; stop: [] }>()

const text = ref('')

function handleSend() {
  const msg = text.value.trim()
  if (!msg) return
  emit('send', msg)
  text.value = ''
}
</script>

<style scoped>
.chat-input {
  display: flex;
  gap: 8px;
  align-items: flex-end;
  padding: 16px 20px;
  background: #fff;
  border-top: 1px solid #ebeef5;
}
.chat-input .el-textarea {
  flex: 1;
}
</style>

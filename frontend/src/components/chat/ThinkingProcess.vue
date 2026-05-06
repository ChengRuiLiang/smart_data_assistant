<template>
  <div class="thinking-process" v-if="nodes.length > 0">
    <div class="thinking-label">
      <el-icon><Loading /></el-icon>
      <span>思考过程</span>
    </div>
    <div class="node-list">
      <el-tag
        v-for="(node, i) in nodes"
        :key="i"
        :type="nodeTagType(node.name)"
        size="small"
        effect="light"
        class="node-tag"
      >
        {{ nodeLabel(node.name) }}
      </el-tag>
    </div>
  </div>
</template>

<script setup lang="ts">
import { Loading } from '@element-plus/icons-vue'
import type { ThinkingNode } from '@/types/chat'

defineProps<{ nodes: ThinkingNode[] }>()

const nodeLabels: Record<string, string> = {
  intent_parse: '意图识别',
  clarify: '追问澄清',
  decompose: '任务分解',
  route: '路由匹配',
  execute: '执行查询',
  synthesize: '结果合并',
  answer: '生成回答',
}

const nodeColors: Record<string, '' | 'success' | 'warning' | 'danger' | 'info'> = {
  intent_parse: '',
  clarify: 'warning',
  decompose: 'info',
  route: '',
  execute: 'success',
  synthesize: 'info',
  answer: 'success',
}

function nodeLabel(name: string) {
  return nodeLabels[name] || name
}

function nodeTagType(name: string): '' | 'success' | 'warning' | 'danger' | 'info' {
  return nodeColors[name] || 'info'
}
</script>

<style scoped>
.thinking-process {
  margin-bottom: 8px;
}
.thinking-label {
  display: flex;
  align-items: center;
  gap: 4px;
  font-size: 12px;
  color: #909399;
  margin-bottom: 6px;
}
.node-list {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}
.node-tag {
  animation: fadeIn 0.3s ease;
}
@keyframes fadeIn {
  from { opacity: 0; transform: scale(0.9); }
  to { opacity: 1; transform: scale(1); }
}
</style>

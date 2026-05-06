<template>
  <el-drawer :model-value="visible" title="API 详情" size="500px" @close="$emit('close')">
    <template v-if="api">
      <el-descriptions :column="1" border>
        <el-descriptions-item label="ID">{{ api.id }}</el-descriptions-item>
        <el-descriptions-item label="名称">{{ api.name }}</el-descriptions-item>
        <el-descriptions-item label="描述">{{ api.description }}</el-descriptions-item>
        <el-descriptions-item label="分类">{{ api.category || '-' }}</el-descriptions-item>
        <el-descriptions-item label="Endpoint">{{ api.endpoint }}</el-descriptions-item>
        <el-descriptions-item label="状态">
          <el-tag :type="api.status === 'active' ? 'success' : 'info'" size="small">{{ api.status }}</el-tag>
        </el-descriptions-item>
        <el-descriptions-item label="版本">{{ api.version }}</el-descriptions-item>
        <el-descriptions-item label="创建时间">{{ api.created_at }}</el-descriptions-item>
        <el-descriptions-item label="更新时间">{{ api.updated_at }}</el-descriptions-item>
      </el-descriptions>

      <el-divider />
      <h4>示例问题</h4>
      <ul class="question-list">
        <li v-for="(q, i) in api.example_questions" :key="i">{{ q }}</li>
      </ul>

      <el-divider />
      <h4>标签</h4>
      <div class="tag-list">
        <el-tag v-for="tag in api.tags" :key="tag" size="small">{{ tag }}</el-tag>
        <span v-if="!api.tags?.length" style="color: #c0c4cc">无</span>
      </div>

      <el-divider />
      <h4>Input Schema</h4>
      <pre class="schema-block">{{ JSON.stringify(api.input_schema, null, 2) }}</pre>

      <h4>Output Schema</h4>
      <pre class="schema-block">{{ JSON.stringify(api.output_schema, null, 2) }}</pre>
    </template>
  </el-drawer>
</template>

<script setup lang="ts">
import type { ApiRegistry } from '@/types/registry'

defineProps<{
  visible: boolean
  api: ApiRegistry | null
}>()

defineEmits<{ close: [] }>()
</script>

<style scoped>
h4 {
  margin: 8px 0;
  font-size: 14px;
}
.question-list {
  padding-left: 20px;
  color: #606266;
  font-size: 13px;
}
.question-list li {
  margin-bottom: 4px;
}
.tag-list {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}
.schema-block {
  background: #f5f7fa;
  padding: 12px;
  border-radius: 4px;
  font-size: 12px;
  overflow-x: auto;
  margin-bottom: 16px;
}
</style>

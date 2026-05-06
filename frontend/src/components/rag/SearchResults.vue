<template>
  <div class="search-results">
    <div v-if="results.length === 0 && searched" class="empty">
      <el-empty description="未找到匹配的 API" />
    </div>
    <div v-for="item in results" :key="item.api_id" class="result-card">
      <div class="result-header">
        <span class="api-name">{{ item.api_name }}</span>
        <el-tag v-if="item.category" size="small" type="info">{{ item.category }}</el-tag>
        <span class="api-id">{{ item.api_id }}</span>
      </div>
      <div class="result-score">
        <span class="score-label">匹配度</span>
        <el-progress
          :percentage="Math.round(item.score * 1000) / 10"
          :stroke-width="8"
          :color="scoreColor(item.score)"
          style="flex: 1"
        />
        <span class="score-value">{{ item.score.toFixed(4) }}</span>
      </div>
      <div class="result-text">{{ item.text }}</div>
    </div>
  </div>
</template>

<script setup lang="ts">
import type { RagSearchResult } from '@/types/rag'

defineProps<{
  results: RagSearchResult[]
  searched: boolean
}>()

function scoreColor(score: number): string {
  if (score >= 0.03) return '#67c23a'
  if (score >= 0.015) return '#e6a23c'
  return '#f56c6c'
}
</script>

<style scoped>
.search-results {
  margin-top: 20px;
}
.result-card {
  background: #fff;
  border: 1px solid #ebeef5;
  border-radius: 8px;
  padding: 16px;
  margin-bottom: 12px;
  transition: box-shadow 0.2s;
}
.result-card:hover {
  box-shadow: 0 2px 12px rgba(0, 0, 0, 0.06);
}
.result-header {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 10px;
}
.api-name {
  font-size: 15px;
  font-weight: 600;
}
.api-id {
  font-size: 12px;
  color: #909399;
  margin-left: auto;
}
.result-score {
  display: flex;
  align-items: center;
  gap: 10px;
  margin-bottom: 10px;
}
.score-label {
  font-size: 12px;
  color: #909399;
  width: 50px;
}
.score-value {
  font-size: 13px;
  font-weight: 600;
  color: #606266;
  width: 60px;
  text-align: right;
}
.result-text {
  font-size: 13px;
  color: #606266;
  line-height: 1.6;
  background: #f5f7fa;
  padding: 10px 12px;
  border-radius: 4px;
  white-space: pre-wrap;
}
</style>

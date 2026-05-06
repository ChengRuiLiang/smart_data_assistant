<template>
  <div class="rag-page">
    <div class="page-header">
      <h2>RAG 混合检索测试</h2>
      <p class="desc">测试 BM25 + 向量混合检索效果，输入自然语言查询匹配 API</p>
    </div>
    <div class="search-bar">
      <el-input
        v-model="query"
        placeholder="输入查询，如：各产品卖了多少钱"
        size="large"
        clearable
        @keydown.enter="handleSearch"
      />
      <div class="search-options">
        <span class="label">返回数量 (top_k)</span>
        <el-slider v-model="topK" :min="1" :max="20" :step="1" show-input style="width: 300px" />
      </div>
      <el-button type="primary" size="large" :loading="loading" @click="handleSearch">
        <el-icon><Search /></el-icon> 检索
      </el-button>
    </div>

    <SearchResults :results="results" :searched="searched" />
  </div>
</template>

<script setup lang="ts">
import { ref } from 'vue'
import { Search } from '@element-plus/icons-vue'
import { searchApis } from '@/api/rag'
import SearchResults from '@/components/rag/SearchResults.vue'
import type { RagSearchResult } from '@/types/rag'

const query = ref('')
const topK = ref(3)
const loading = ref(false)
const searched = ref(false)
const results = ref<RagSearchResult[]>([])

async function handleSearch() {
  if (!query.value.trim()) return
  loading.value = true
  searched.value = true
  try {
    const res = await searchApis({ query: query.value, top_k: topK.value })
    results.value = res.results
  } finally {
    loading.value = false
  }
}
</script>

<style scoped>
.rag-page {
  padding: 20px;
  height: 100%;
}
.page-header {
  margin-bottom: 20px;
}
.page-header h2 {
  font-size: 20px;
  font-weight: 500;
}
.page-header .desc {
  font-size: 13px;
  color: #909399;
  margin-top: 4px;
}
.search-bar {
  background: #fff;
  padding: 20px;
  border-radius: 8px;
  display: flex;
  flex-direction: column;
  gap: 12px;
}
.search-options {
  display: flex;
  align-items: center;
  gap: 12px;
}
.search-options .label {
  font-size: 13px;
  color: #606266;
  white-space: nowrap;
}
</style>

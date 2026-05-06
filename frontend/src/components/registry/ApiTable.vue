<template>
  <div class="api-table">
    <div class="table-toolbar">
      <div class="filters">
        <el-select v-model="filterCategory" placeholder="分类" clearable style="width: 140px" @change="onFilter">
          <el-option label="sales" value="sales" />
          <el-option label="inventory" value="inventory" />
          <el-option label="customer" value="customer" />
          <el-option label="finance" value="finance" />
        </el-select>
        <el-select v-model="filterStatus" placeholder="状态" clearable style="width: 120px" @change="onFilter">
          <el-option label="active" value="active" />
          <el-option label="disabled" value="disabled" />
        </el-select>
      </div>
      <el-button type="primary" @click="$emit('create')">
        <el-icon><Plus /></el-icon> 新增API
      </el-button>
    </div>

    <el-table :data="apis" v-loading="loading" border stripe>
      <el-table-column prop="id" label="ID" width="180" show-overflow-tooltip />
      <el-table-column prop="name" label="名称" width="160" show-overflow-tooltip />
      <el-table-column prop="category" label="分类" width="100" />
      <el-table-column prop="status" label="状态" width="90">
        <template #default="{ row }">
          <el-tag :type="row.status === 'active' ? 'success' : 'info'" size="small">
            {{ row.status }}
          </el-tag>
        </template>
      </el-table-column>
      <el-table-column prop="version" label="版本" width="70" align="center" />
      <el-table-column prop="description" label="描述" show-overflow-tooltip />
      <el-table-column label="操作" width="200" fixed="right">
        <template #default="{ row }">
          <el-button link type="primary" @click="$emit('detail', row.id)">详情</el-button>
          <el-button link type="primary" @click="$emit('edit', row.id)">编辑</el-button>
          <el-popconfirm title="确认删除？" @confirm="$emit('delete', row.id)">
            <template #reference>
              <el-button link type="danger">删除</el-button>
            </template>
          </el-popconfirm>
        </template>
      </el-table-column>
    </el-table>

    <el-pagination
      v-if="total > 0"
      layout="total, prev, pager, next"
      :total="total"
      :page-size="pageSize"
      :current-page="page"
      @current-change="$emit('page-change', $event)"
      style="margin-top: 16px; justify-content: flex-end"
    />
  </div>
</template>

<script setup lang="ts">
import { ref } from 'vue'
import { Plus } from '@element-plus/icons-vue'
import type { ApiRegistry } from '@/types/registry'

defineProps<{
  apis: ApiRegistry[]
  total: number
  page: number
  pageSize: number
  loading: boolean
}>()

const emit = defineEmits<{
  create: []
  edit: [id: string]
  detail: [id: string]
  delete: [id: string]
  'page-change': [page: number]
  filter: [category: string, status: string]
}>()

const filterCategory = ref('')
const filterStatus = ref('')

function onFilter() {
  emit('filter', filterCategory.value, filterStatus.value)
}
</script>

<style scoped>
.table-toolbar {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 16px;
}
.filters {
  display: flex;
  gap: 8px;
}
</style>

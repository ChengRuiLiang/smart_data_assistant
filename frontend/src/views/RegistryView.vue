<template>
  <div class="registry-page">
    <div class="page-header">
      <h2>API 注册管理</h2>
    </div>
    <div class="page-body">
      <ApiTable
        :apis="store.apis"
        :total="store.total"
        :page="store.params.page"
        :page-size="store.params.page_size"
        :loading="store.loading"
        @create="openCreate"
        @edit="openEdit"
        @detail="openDetail"
        @delete="handleDelete"
        @page-change="store.setPage"
        @filter="(c: string, s: string) => store.setFilter({ category: c, status: s })"
      />
    </div>

    <ApiFormDialog
      :visible="formVisible"
      :is-edit="isEdit"
      :initial-data="editData"
      @close="formVisible = false"
      @submit="handleSubmit"
    />

    <ApiDetailDrawer
      :visible="detailVisible"
      :api="detailData"
      @close="detailVisible = false"
    />
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { ElMessage } from 'element-plus'
import { useRegistryStore } from '@/stores/registry'
import { createApi, updateApi, deleteApi, getApi } from '@/api/registry'
import ApiTable from '@/components/registry/ApiTable.vue'
import ApiFormDialog from '@/components/registry/ApiFormDialog.vue'
import ApiDetailDrawer from '@/components/registry/ApiDetailDrawer.vue'
import type { ApiRegistry, ApiRegistryCreate, ApiRegistryUpdate } from '@/types/registry'

const store = useRegistryStore()

const formVisible = ref(false)
const isEdit = ref(false)
const editData = ref<ApiRegistry | null>(null)

const detailVisible = ref(false)
const detailData = ref<ApiRegistry | null>(null)

onMounted(() => store.loadApis())

function openCreate() {
  isEdit.value = false
  editData.value = null
  formVisible.value = true
}

async function openEdit(id: string) {
  isEdit.value = true
  editData.value = await getApi(id)
  formVisible.value = true
}

async function openDetail(id: string) {
  detailData.value = await getApi(id)
  detailVisible.value = true
}

async function handleDelete(id: string) {
  await deleteApi(id)
  ElMessage.success('删除成功')
  store.loadApis()
}

async function handleSubmit(data: ApiRegistryCreate | ApiRegistryUpdate) {
  try {
    if (isEdit.value && editData.value) {
      await updateApi(editData.value.id, data as ApiRegistryUpdate)
      ElMessage.success('更新成功')
    } else {
      await createApi(data as ApiRegistryCreate)
      ElMessage.success('创建成功')
    }
    formVisible.value = false
    store.loadApis()
  } catch {
    // 错误已由 request.ts 拦截器统一处理显示
  }
}
</script>

<style scoped>
.registry-page {
  padding: 20px;
  height: 100%;
}
.page-header {
  margin-bottom: 16px;
}
.page-header h2 {
  font-size: 20px;
  font-weight: 500;
}
.page-body {
  background: #fff;
  padding: 20px;
  border-radius: 8px;
}
</style>

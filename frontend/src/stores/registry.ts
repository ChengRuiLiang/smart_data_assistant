import { defineStore } from 'pinia'
import { ref } from 'vue'
import { listApis } from '@/api/registry'
import type { ApiRegistry, ListParams } from '@/types/registry'

export const useRegistryStore = defineStore('registry', () => {
  const apis = ref<ApiRegistry[]>([])
  const total = ref(0)
  const loading = ref(false)
  const params = ref<Required<ListParams>>({
    category: '',
    status: '',
    page: 1,
    page_size: 20,
  })

  async function loadApis() {
    loading.value = true
    try {
      const query: ListParams = {}
      if (params.value.category) query.category = params.value.category
      if (params.value.status) query.status = params.value.status
      query.page = params.value.page
      query.page_size = params.value.page_size

      const res = await listApis(query)
      apis.value = res.items
      total.value = res.total
    } finally {
      loading.value = false
    }
  }

  function setPage(page: number) {
    params.value.page = page
    loadApis()
  }

  function setFilter(filter: { category?: string; status?: string }) {
    if (filter.category !== undefined) params.value.category = filter.category
    if (filter.status !== undefined) params.value.status = filter.status
    params.value.page = 1
    loadApis()
  }

  return { apis, total, loading, params, loadApis, setPage, setFilter }
})

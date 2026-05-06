import request from './request'
import type {
  ApiRegistry,
  ApiRegistryCreate,
  ApiRegistryUpdate,
  ListParams,
  PaginatedList,
} from '@/types/registry'

const BASE = '/api/registry'

/** 查询 API 列表（分页 + 过滤） */
export async function listApis(params?: ListParams) {
  const { data } = await request.get<PaginatedList<ApiRegistry>>(BASE, { params })
  return data
}

/** 获取单条 API 详情 */
export async function getApi(apiId: string) {
  const { data } = await request.get<ApiRegistry>(`${BASE}/${apiId}`)
  return data
}

/** 创建 API */
export async function createApi(body: ApiRegistryCreate) {
  const { data } = await request.post<ApiRegistry>(BASE, body)
  return data
}

/** 更新 API */
export async function updateApi(apiId: string, body: ApiRegistryUpdate) {
  const { data } = await request.put<ApiRegistry>(`${BASE}/${apiId}`, body)
  return data
}

/** 删除 API */
export async function deleteApi(apiId: string) {
  await request.delete(`${BASE}/${apiId}`)
}

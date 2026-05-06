import request from './request'
import type { RagSearchRequest, RagSearchResponse } from '@/types/rag'

/** RAG 混合检索 */
export async function searchApis(params: RagSearchRequest) {
  const { data } = await request.post<RagSearchResponse>('/api/registry/search', params)
  return data
}

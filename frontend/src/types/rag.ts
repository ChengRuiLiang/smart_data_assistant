/** RAG 检索请求 */
export interface RagSearchRequest {
  query: string
  top_k?: number
}

/** RAG 检索单条结果 */
export interface RagSearchResult {
  api_id: string
  api_name: string
  category: string | null
  score: number
  text: string
}

/** RAG 检索响应 */
export interface RagSearchResponse {
  query: string
  results: RagSearchResult[]
}

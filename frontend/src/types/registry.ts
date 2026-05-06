/** API 注册记录 */
export interface ApiRegistry {
  id: string
  name: string
  description: string
  category: string | null
  endpoint: string
  input_schema: Record<string, unknown>
  output_schema: Record<string, unknown>
  example_questions: string[]
  tags: string[] | null
  status: 'active' | 'disabled'
  version: number
  created_at: string
  updated_at: string
}

/** 创建 API 请求 */
export interface ApiRegistryCreate {
  id: string
  name: string
  description: string
  category?: string
  endpoint: string
  input_schema: Record<string, unknown>
  output_schema: Record<string, unknown>
  example_questions: string[]
  tags?: string[]
  status?: 'active' | 'disabled'
}

/** 更新 API 请求（所有字段可选） */
export interface ApiRegistryUpdate {
  name?: string
  description?: string
  category?: string
  endpoint?: string
  input_schema?: Record<string, unknown>
  output_schema?: Record<string, unknown>
  example_questions?: string[]
  tags?: string[]
  status?: 'active' | 'disabled'
}

/** 分页列表响应 */
export interface PaginatedList<T> {
  items: T[]
  total: number
  page: number
  page_size: number
}

/** 列表查询参数 */
export interface ListParams {
  category?: string
  status?: string
  page?: number
  page_size?: number
}

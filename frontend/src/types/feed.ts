import type { Article } from './article'

export interface FeedResponse {
  items: Article[]
  next_cursor: string | null
  has_more: boolean
}

export interface FeedListParams {
  limit?: number
  cursor?: string
}

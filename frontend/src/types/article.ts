import type { Topic } from './topic'

export type ArticleStatus = 'draft' | 'published' | 'archived'

export interface ArticlePublisher {
  id: string
  name: string
  slug: string
  description: string | null
  website_url: string | null
  logo_url: string | null
  is_active: boolean
  created_at: string
  updated_at: string
}

export interface Article {
  id: string
  publisher_id: string
  author_id: string | null
  title: string
  slug: string
  summary: string | null
  content: string
  source_url: string | null
  image_url: string | null
  language: string
  status: ArticleStatus
  published_at: string | null
  created_at: string
  updated_at: string
  publisher: ArticlePublisher
  topics: Topic[]
}

export interface ArticleListResponse {
  items: Article[]
  total: number
  limit: number
  offset: number
}

export interface ArticleListParams {
  limit?: number
  offset?: number
  publisher_id?: string
  topic_id?: string
  language?: string
  search?: string
}

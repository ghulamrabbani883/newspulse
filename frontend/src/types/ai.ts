export interface SemanticSearchResult {
  chunk_id: string
  article_id: string
  article_title: string
  article_slug: string
  excerpt: string
  similarity: number
}

export interface SemanticSearchResponse {
  query: string
  results: SemanticSearchResult[]
  count: number
}

export interface ResearchSource {
  chunk_id: string
  article_id: string
  article_title: string
  article_slug: string
  excerpt: string
  similarity: number
}

export interface ResearchAnswer {
  answer: string
  sources: ResearchSource[]
  grounded: boolean
}

export interface ExtractedEntity {
  name: string
  entity_type: string
}

export interface ArticleIntelligence {
  article_id: string
  article_title: string
  summary: string
  key_points: string[]
  topics: string[]
  entities: ExtractedEntity[]
  language: string
  sentiment: string
  confidence: number
}

export type ArticleIndexStatus =
  | 'queued'
  | 'running'
  | 'succeeded'
  | 'failed'

export interface ArticleIndexResponse {
  article_id: string
  task_id: string
  status: ArticleIndexStatus
  message: string
}

export interface ArticleIndexStatusResponse extends ArticleIndexResponse {
  created_at: string
  updated_at: string
  completed_at: string | null
}

export interface Topic {
  id: string
  name: string
  slug: string
  description: string | null
  created_at: string
}

export interface TopicListParams {
  limit?: number
  offset?: number
  search?: string
}

export interface TopicCreatePayload {
  name: string
  slug: string
  description?: string | null
}

export type TopicUpdatePayload = Partial<TopicCreatePayload>

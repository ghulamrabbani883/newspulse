export interface UserNotification {
  id: string
  article_id: string
  title: string
  message: string
  is_read: boolean
  created_at: string
  read_at: string | null
}

export interface NotificationListResponse {
  items: UserNotification[]
  total: number
  limit: number
  offset: number
}

export interface UnreadCountResponse {
  unread_count: number
}

export interface DigestPreferences {
  email_digest_enabled: boolean
}

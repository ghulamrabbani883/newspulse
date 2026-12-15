export interface AccountSession {
  id: string
  created_at: string
  expires_at: string
  is_current: boolean
}

export interface PasswordChangePayload {
  current_password: string
  new_password: string
}

export interface AccountStats {
  articles_read: number
  topics_followed: number
  saved_stories: number
}

export interface BookmarkStatus {
  is_bookmarked: boolean
}

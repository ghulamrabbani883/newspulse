import type { UserRole } from './auth'

export interface AdminUser {
  id: string
  email: string
  display_name: string | null
  role: UserRole
  is_active: boolean
  is_verified: boolean
  created_at: string
}

export interface AdminUserListResponse {
  items: AdminUser[]
  total: number
  limit: number
  offset: number
}

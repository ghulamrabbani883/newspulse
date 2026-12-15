
import type {
  AuthTokens,
  LoginPayload,
  RegisterPayload,
  UserRole,
  User,
} from '../types/auth'
import type {
  AccountStats,
  AccountSession,
  BookmarkStatus,
  PasswordChangePayload,
} from '../types/account'
import type {
  Article,
  ArticleCreatePayload,
  ArticleListParams,
  ArticleListResponse,
  ArticleManagementParams,
  ArticlePublisher,
  ArticleUpdatePayload,
  PublisherCreatePayload,
  PublisherListResponse,
  PublisherUpdatePayload,
} from '../types/article'
import type { AdminUser, AdminUserListResponse } from '../types/admin'
import type {
  ArticleIndexResponse,
  ArticleIndexStatusResponse,
  ArticleIntelligence,
  ResearchAnswer,
  SemanticSearchResponse,
} from '../types/ai'
import type { FeedListParams, FeedResponse } from '../types/feed'
import type {
  DigestPreferences,
  NotificationListResponse,
  UnreadCountResponse,
  UserNotification,
} from '../types/notification'
import type {
  Topic,
  TopicCreatePayload,
  TopicListParams,
  TopicUpdatePayload,
} from '../types/topic'

const API_BASE_URL = '/api'
const CATALOG_PAGE_SIZE = 100

let accessToken: string | null = null
let refreshPromise: Promise<string | null> | null = null

export class ApiError extends Error {
  public readonly status: number
  public readonly detail?: unknown

  constructor(
    message: string,
    status: number,
    detail?: unknown,
  ) {
    super(message)
    this.status = status
    this.detail = detail
    this.name = 'ApiError'
  }
}

export function setAccessToken(token: string | null) {
  accessToken = token
}

export function getAccessToken() {
  return accessToken
}

function getCsrfToken(): string | null {
  const cookie = document.cookie
    .split('; ')
    .find((item) => item.startsWith('newspulse_csrf='))

  if (!cookie) return null

  return decodeURIComponent(cookie.substring('newspulse_csrf='.length))
}

function isUnsafeMethod(method: string) {
  return ['POST', 'PUT', 'PATCH', 'DELETE'].includes(method.toUpperCase())
}

async function parseResponse<T>(response: Response): Promise<T> {
  if (response.status === 204) {
    return undefined as T
  }

  const contentType = response.headers.get('content-type') ?? ''

  const data = contentType.includes('application/json')
    ? await response.json()
    : await response.text()

  if (!response.ok) {
    const errorDetail =
      typeof data === 'object' && data !== null
        ? 'detail' in data
          ? data.detail
          : 'message' in data
            ? data.message
            : undefined
        : data
    const message =
      typeof errorDetail === 'string' && errorDetail
        ? errorDetail
        : Array.isArray(errorDetail)
          ? errorDetail
              .map((item) =>
                typeof item === 'object' &&
                item !== null &&
                'msg' in item &&
                typeof item.msg === 'string'
                  ? item.msg
                  : null,
              )
              .filter((item): item is string => item !== null)
              .join('; ') || 'Request failed'
          : 'Request failed'

    throw new ApiError(message, response.status, data)
  }

  return data as T
}

async function performRefresh(): Promise<string | null> {
  const csrfToken = getCsrfToken()

  if (!csrfToken) {
    setAccessToken(null)
    return null
  }

  try {
    const response = await fetch(`${API_BASE_URL}/auth/refresh`, {
      method: 'POST',
      credentials: 'include',
      headers: {
        'Content-Type': 'application/json',
        'X-CSRF-Token': csrfToken,
      },
    })

    if (!response.ok) {
      setAccessToken(null)
      return null
    }

    const tokens = await response.json() as AuthTokens
    setAccessToken(tokens.access_token)

    return tokens.access_token
  } catch {
    setAccessToken(null)
    return null
  }
}

export async function refreshAccessToken(): Promise<string | null> {
  if (!refreshPromise) {
    refreshPromise = performRefresh().finally(() => {
      refreshPromise = null
    })
  }

  return refreshPromise
}

interface ApiRequestOptions extends Omit<RequestInit, 'body'> {
  body?: unknown
  auth?: boolean
  retryOnUnauthorized?: boolean
}

export async function apiFetch<T>(
  path: string,
  options: ApiRequestOptions = {},
): Promise<T> {
  const {
    body,
    auth = true,
    retryOnUnauthorized = true,
    headers: customHeaders,
    ...requestOptions
  } = options

  const method = requestOptions.method ?? 'GET'
  const headers = new Headers(customHeaders)

  if (body !== undefined) {
    headers.set('Content-Type', 'application/json')
  }

  if (auth && accessToken) {
    headers.set('Authorization', `Bearer ${accessToken}`)
  }

  if (isUnsafeMethod(method)) {
    const csrfToken = getCsrfToken()

    if (csrfToken) {
      headers.set('X-CSRF-Token', csrfToken)
    }
  }

  const response = await fetch(`${API_BASE_URL}${path}`, {
    ...requestOptions,
    method,
    headers,
    credentials: 'include',
    body: body === undefined ? undefined : JSON.stringify(body),
  })

  if (
    response.status === 401 &&
    auth &&
    retryOnUnauthorized &&
    !path.startsWith('/auth/')
  ) {
    const newToken = await refreshAccessToken()

    if (newToken) {
      return apiFetch<T>(path, {
        ...options,
        retryOnUnauthorized: false,
      })
    }

    setAccessToken(null)
  }

  return parseResponse<T>(response)
}

export const authApi = {
  async login(payload: LoginPayload): Promise<AuthTokens> {
    const tokens = await apiFetch<AuthTokens>('/auth/login', {
      method: 'POST',
      body: payload,
      auth: false,
      retryOnUnauthorized: false,
    })

    setAccessToken(tokens.access_token)
    return tokens
  },

  register(payload: RegisterPayload) {
    return apiFetch<User>('/auth/register', {
      method: 'POST',
      body: payload,
      auth: false,
      retryOnUnauthorized: false,
    })
  },

  async me(): Promise<User> {
    return apiFetch<User>('/auth/me')
  },

  async logout(): Promise<void> {
    try {
      await apiFetch<void>('/auth/logout', {
        method: 'POST',
        retryOnUnauthorized: false,
      })
    } finally {
      setAccessToken(null)
    }
  },
}

export const accountApi = {
  stats() {
    return apiFetch<AccountStats>('/account/stats')
  },

  sessions() {
    return apiFetch<AccountSession[]>('/account/sessions')
  },

  bookmarks() {
    return apiFetch<Article[]>('/account/bookmarks')
  },

  bookmarkStatus(articleId: string) {
    return apiFetch<BookmarkStatus>(
      `/account/bookmarks/${encodeURIComponent(articleId)}`,
    )
  },

  saveBookmark(articleId: string) {
    return apiFetch<void>(
      `/account/bookmarks/${encodeURIComponent(articleId)}`,
      { method: 'PUT' },
    )
  },

  removeBookmark(articleId: string) {
    return apiFetch<void>(
      `/account/bookmarks/${encodeURIComponent(articleId)}`,
      { method: 'DELETE' },
    )
  },

  recordArticleRead(articleId: string) {
    return apiFetch<void>(
      `/account/articles/${encodeURIComponent(articleId)}/read`,
      { method: 'POST' },
    )
  },

  changePassword(payload: PasswordChangePayload) {
    return apiFetch<void>('/account/password', {
      method: 'POST',
      body: payload,
    })
  },

  revokeSession(sessionId: string) {
    return apiFetch<void>(
      `/account/sessions/${encodeURIComponent(sessionId)}`,
      { method: 'DELETE' },
    )
  },

  revokeAllSessions() {
    return apiFetch<void>('/account/sessions', { method: 'DELETE' })
  },
}

export const articleApi = {
  get(slug: string) {
    return apiFetch<Article>(
      `/articles/${encodeURIComponent(slug)}`,
      { auth: false, retryOnUnauthorized: false },
    )
  },

  list(params: ArticleListParams = {}) {
    const query = new URLSearchParams()

    for (const [key, value] of Object.entries(params)) {
      if (value !== undefined && value !== '') {
        query.set(key, String(value))
      }
    }

    const queryString = query.toString()

    return apiFetch<ArticleListResponse>(
      `/articles${queryString ? `?${queryString}` : ''}`,
      { auth: false, retryOnUnauthorized: false },
    )
  },

  manage(params: ArticleManagementParams) {
    const query = new URLSearchParams({
      limit: String(params.limit),
      offset: String(params.offset),
    })

    if (params.status) {
      query.set('status', params.status)
    }

    if (params.search) {
      query.set('search', params.search)
    }

    return apiFetch<ArticleListResponse>(`/articles/manage?${query.toString()}`)
  },

  create(payload: ArticleCreatePayload) {
    return apiFetch<Article>('/articles', {
      method: 'POST',
      body: payload,
    })
  },

  update(articleId: string, payload: ArticleUpdatePayload) {
    return apiFetch<Article>(
      `/articles/${encodeURIComponent(articleId)}`,
      { method: 'PATCH', body: payload },
    )
  },

  publish(articleId: string) {
    return apiFetch<Article>(
      `/articles/${encodeURIComponent(articleId)}/publish`,
      { method: 'POST' },
    )
  },

  archive(articleId: string) {
    return apiFetch<Article>(
      `/articles/${encodeURIComponent(articleId)}/archive`,
      { method: 'POST' },
    )
  },

  remove(articleId: string) {
    return apiFetch<void>(
      `/articles/${encodeURIComponent(articleId)}`,
      { method: 'DELETE' },
    )
  },
}

export const publisherApi = {
  list(params: { limit?: number; offset?: number } = {}) {
    const query = new URLSearchParams({
      limit: String(params.limit ?? CATALOG_PAGE_SIZE),
      offset: String(params.offset ?? 0),
    })

    return apiFetch<ArticlePublisher[]>(`/publishers?${query.toString()}`, {
      auth: false,
      retryOnUnauthorized: false,
    })
  },

  manage(params: { limit: number; offset: number }) {
    const query = new URLSearchParams({
      limit: String(params.limit),
      offset: String(params.offset),
    })

    return apiFetch<PublisherListResponse>(
      `/publishers/manage?${query.toString()}`,
    )
  },

  create(payload: PublisherCreatePayload) {
    return apiFetch<ArticlePublisher>('/publishers', {
      method: 'POST',
      body: payload,
    })
  },

  update(publisherId: string, payload: PublisherUpdatePayload) {
    return apiFetch<ArticlePublisher>(
      `/publishers/${encodeURIComponent(publisherId)}`,
      { method: 'PATCH', body: payload },
    )
  },
}

export const feedApi = {
  list(params: FeedListParams = {}) {
    const query = new URLSearchParams()

    if (params.limit !== undefined) {
      query.set('limit', String(params.limit))
    }

    if (params.cursor) {
      query.set('cursor', params.cursor)
    }

    return apiFetch<FeedResponse>(`/feed?${query.toString()}`)
  },
}

export const topicPreferencesApi = {
  list() {
    return apiFetch<Topic[]>('/account/topics')
  },

  follow(topicId: string) {
    return apiFetch<void>(
      `/account/topics/${encodeURIComponent(topicId)}`,
      { method: 'PUT' },
    )
  },

  unfollow(topicId: string) {
    return apiFetch<void>(
      `/account/topics/${encodeURIComponent(topicId)}`,
      { method: 'DELETE' },
    )
  },
}

export const topicApi = {
  list(params: TopicListParams = {}) {
    const query = new URLSearchParams()

    if (params.limit !== undefined) {
      query.set('limit', String(params.limit))
    }

    if (params.offset !== undefined) {
      query.set('offset', String(params.offset))
    }

    if (params.search) {
      query.set('search', params.search)
    }

    const queryString = query.toString()

    return apiFetch<Topic[]>(`/topics${queryString ? `?${queryString}` : ''}`, {
      auth: false,
      retryOnUnauthorized: false,
    })
  },

  create(payload: TopicCreatePayload) {
    return apiFetch<Topic>('/topics', {
      method: 'POST',
      body: payload,
    })
  },

  update(topicId: string, payload: TopicUpdatePayload) {
    return apiFetch<Topic>(`/topics/${encodeURIComponent(topicId)}`, {
      method: 'PATCH',
      body: payload,
    })
  },
}

export const notificationsApi = {
  list(params: { limit: number; offset: number }) {
    const query = new URLSearchParams({
      limit: String(params.limit),
      offset: String(params.offset),
    })

    return apiFetch<NotificationListResponse>(
      `/account/notifications?${query.toString()}`,
    )
  },

  unreadCount() {
    return apiFetch<UnreadCountResponse>(
      '/account/notifications/unread-count',
    )
  },

  markRead(notificationId: string) {
    return apiFetch<UserNotification>(
      `/account/notifications/${encodeURIComponent(notificationId)}/read`,
      { method: 'PATCH' },
    )
  },

  markAllRead() {
    return apiFetch<{ updated_count: number }>(
      '/account/notifications/read-all',
      { method: 'PATCH' },
    )
  },
}

export const digestPreferencesApi = {
  get() {
    return apiFetch<DigestPreferences>('/account/digest-preferences')
  },

  update(emailDigestEnabled: boolean) {
    return apiFetch<DigestPreferences>('/account/digest-preferences', {
      method: 'PATCH',
      body: { email_digest_enabled: emailDigestEnabled },
    })
  },
}

export const adminApi = {
  users(params: { limit: number; offset: number; role?: UserRole }) {
    const query = new URLSearchParams({
      limit: String(params.limit),
      offset: String(params.offset),
    })

    if (params.role) {
      query.set('role', params.role)
    }

    return apiFetch<AdminUserListResponse>(`/admin/users?${query.toString()}`)
  },

  updateUserRole(userId: string, role: AdminUser['role']) {
    return apiFetch<AdminUser>(
      `/admin/users/${encodeURIComponent(userId)}/role`,
      { method: 'PATCH', body: { role } },
    )
  },

  updateUserStatus(userId: string, isActive: boolean) {
    return apiFetch<AdminUser>(
      `/admin/users/${encodeURIComponent(userId)}/status`,
      { method: 'PATCH', body: { is_active: isActive } },
    )
  },
}

export const aiApi = {
  semanticSearch(query: string, limit = 5) {
    return apiFetch<SemanticSearchResponse>('/ai/search', {
      method: 'POST',
      body: { query, limit },
    })
  },

  ask(question: string) {
    return apiFetch<ResearchAnswer>('/ai/ask', {
      method: 'POST',
      body: { question },
    })
  },

  analyzeArticle(articleId: string) {
    return apiFetch<ArticleIntelligence>(
      `/ai/articles/${encodeURIComponent(articleId)}/intelligence`,
      { method: 'POST' },
    )
  },

  indexArticle(articleId: string) {
    return apiFetch<ArticleIndexResponse>(
      `/ai/articles/${encodeURIComponent(articleId)}/index`,
      { method: 'POST' },
    )
  },

  indexStatus(taskId: string) {
    return apiFetch<ArticleIndexStatusResponse>(
      `/ai/tasks/${encodeURIComponent(taskId)}`,
    )
  },
}

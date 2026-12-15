import { useEffect, useState, type FormEvent } from 'react'
import { useToast } from '../context/ToastContext'
import { articleApi, publisherApi, topicApi } from '../lib/api'
import type {
  Article,
  ArticleCreatePayload,
  ArticlePublisher,
  ArticleStatus,
} from '../types/article'
import type { Topic } from '../types/topic'
import { Button, Card, Input } from '../components/ui'

const PAGE_SIZE = 20
const TOPIC_PAGE_SIZE = 100
const ARTICLE_STATUSES: ArticleStatus[] = ['draft', 'published', 'archived']

interface ArticleFormState {
  publisher_id: string
  title: string
  slug: string
  summary: string
  content: string
  source_url: string
  image_url: string
  language: string
  topic_ids: string[]
}

const EMPTY_FORM: ArticleFormState = {
  publisher_id: '',
  title: '',
  slug: '',
  summary: '',
  content: '',
  source_url: '',
  image_url: '',
  language: 'en',
  topic_ids: [],
}

function formatCreatedDate(value: string) {
  const date = new Date(value)

  if (Number.isNaN(date.getTime())) {
    return 'Date unavailable'
  }

  return new Intl.DateTimeFormat(undefined, {
    dateStyle: 'medium',
  }).format(date)
}

function getStatusClass(status: ArticleStatus) {
  if (status === 'published') {
    return 'bg-emerald-100 text-emerald-800 dark:bg-emerald-950 dark:text-emerald-300'
  }

  if (status === 'archived') {
    return 'bg-gray-100 text-gray-600 dark:bg-gray-800 dark:text-gray-300'
  }

  return 'bg-amber-100 text-amber-800 dark:bg-amber-950 dark:text-amber-300'
}

export function AdminArticlesPage() {
  const showToast = useToast()
  const [articles, setArticles] = useState<Article[]>([])
  const [publishers, setPublishers] = useState<ArticlePublisher[]>([])
  const [topics, setTopics] = useState<Topic[]>([])
  const [topicsOffset, setTopicsOffset] = useState(0)
  const [hasMoreTopics, setHasMoreTopics] = useState(false)
  const [loadingMoreTopics, setLoadingMoreTopics] = useState(false)
  const [statusFilter, setStatusFilter] = useState<ArticleStatus | ''>('')
  const [searchInput, setSearchInput] = useState('')
  const [search, setSearch] = useState('')
  const [page, setPage] = useState(0)
  const [total, setTotal] = useState(0)
  const [isLoading, setIsLoading] = useState(true)
  const [hasLoadError, setHasLoadError] = useState(false)
  const [reloadKey, setReloadKey] = useState(0)
  const [isFormOpen, setIsFormOpen] = useState(false)
  const [editingArticle, setEditingArticle] = useState<Article | null>(null)
  const [form, setForm] = useState<ArticleFormState>(EMPTY_FORM)
  const [updatingArticleId, setUpdatingArticleId] = useState<string | null>(null)

  useEffect(() => {
    let isCurrentRequest = true

    Promise.all([
      publisherApi.list({ limit: TOPIC_PAGE_SIZE }),
      topicApi.list({ limit: TOPIC_PAGE_SIZE }),
    ])
      .then(([publisherResponse, topicResponse]) => {
        if (isCurrentRequest) {
          setPublishers(publisherResponse)
          setTopics(topicResponse)
          setTopicsOffset(topicResponse.length)
          setHasMoreTopics(topicResponse.length === TOPIC_PAGE_SIZE)
        }
      })
      .catch((cause: unknown) => {
        if (isCurrentRequest) {
          showToast(
            cause instanceof Error
              ? cause.message
              : 'Unable to load article options.',
          )
        }
      })

    return () => {
      isCurrentRequest = false
    }
  }, [showToast])

  useEffect(() => {
    let isCurrentRequest = true

    articleApi
      .manage({
        limit: PAGE_SIZE,
        offset: page * PAGE_SIZE,
        status: statusFilter || undefined,
        search,
      })
      .then((response) => {
        if (isCurrentRequest) {
          setArticles(response.items)
          setTotal(response.total)
          setHasLoadError(false)
        }
      })
      .catch((cause: unknown) => {
        if (isCurrentRequest) {
          setHasLoadError(true)
          showToast(
            cause instanceof Error
              ? cause.message
              : 'Unable to load articles.',
          )
        }
      })
      .finally(() => {
        if (isCurrentRequest) {
          setIsLoading(false)
        }
      })

    return () => {
      isCurrentRequest = false
    }
  }, [page, reloadKey, search, showToast, statusFilter])

  const resetForm = () => {
    setForm(EMPTY_FORM)
    setEditingArticle(null)
    setIsFormOpen(false)
  }

  const startEditing = (article: Article) => {
    setTopics((current) => {
      const currentIds = new Set(current.map((topic) => topic.id))
      return [
        ...current,
        ...article.topics.filter((topic) => !currentIds.has(topic.id)),
      ]
    })
    setEditingArticle(article)
    setForm({
      publisher_id: article.publisher_id,
      title: article.title,
      slug: article.slug,
      summary: article.summary ?? '',
      content: article.content,
      source_url: article.source_url ?? '',
      image_url: article.image_url ?? '',
      language: article.language,
      topic_ids: article.topics.map((topic) => topic.id),
    })
    setIsFormOpen(true)
  }

  const reloadArticles = () => {
    setIsLoading(true)
    setReloadKey((key) => key + 1)
  }

  const loadMoreTopics = async () => {
    setLoadingMoreTopics(true)
    try {
      const nextTopics = await topicApi.list({
        limit: TOPIC_PAGE_SIZE,
        offset: topicsOffset,
      })
      setTopics((current) => {
        const currentIds = new Set(current.map((topic) => topic.id))
        return [
          ...current,
          ...nextTopics.filter((topic) => !currentIds.has(topic.id)),
        ]
      })
      setTopicsOffset((offset) => offset + nextTopics.length)
      setHasMoreTopics(nextTopics.length === TOPIC_PAGE_SIZE)
    } catch (cause: unknown) {
      showToast(
        cause instanceof Error
          ? cause.message
          : 'Unable to load more topics.',
      )
    } finally {
      setLoadingMoreTopics(false)
    }
  }

  const submitSearch = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    const nextSearch = searchInput.trim()

    if (nextSearch === search && page === 0) {
      reloadArticles()
      return
    }

    setIsLoading(true)
    setSearch(nextSearch)
    setPage(0)
  }

  const submitArticle = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    const payload: ArticleCreatePayload = {
      publisher_id: form.publisher_id,
      title: form.title.trim(),
      slug: form.slug.trim(),
      summary: form.summary.trim() || null,
      content: form.content.trim(),
      source_url: form.source_url.trim() || null,
      image_url: form.image_url.trim() || null,
      language: form.language.trim() || 'en',
      topic_ids: form.topic_ids,
    }

    setUpdatingArticleId(editingArticle?.id ?? 'new')

    try {
      if (editingArticle) {
        await articleApi.update(editingArticle.id, payload)
      } else {
        await articleApi.create(payload)
      }

      resetForm()
      setIsLoading(true)
      setPage(0)
      setReloadKey((key) => key + 1)
    } catch (cause: unknown) {
      showToast(
        cause instanceof Error ? cause.message : 'Unable to save the article.',
      )
    } finally {
      setUpdatingArticleId(null)
    }
  }

  const changeArticleStatus = async (
    article: Article,
    action: 'publish' | 'archive',
  ) => {
    if (
      action === 'archive' &&
      !window.confirm(`Archive "${article.title}"?`)
    ) {
      return
    }

    setUpdatingArticleId(article.id)

    try {
      if (action === 'publish') {
        await articleApi.publish(article.id)
      } else {
        await articleApi.archive(article.id)
      }

      setIsLoading(true)
      setReloadKey((key) => key + 1)
    } catch (cause: unknown) {
      showToast(
        cause instanceof Error
          ? cause.message
          : `Unable to ${action} the article.`,
      )
    } finally {
      setUpdatingArticleId(null)
    }
  }

  const deleteArticle = async (article: Article) => {
    if (!window.confirm(`Delete "${article.title}"? This cannot be undone.`)) {
      return
    }

    setUpdatingArticleId(article.id)

    try {
      await articleApi.remove(article.id)
      setIsLoading(true)
      setReloadKey((key) => key + 1)
    } catch (cause: unknown) {
      showToast(
        cause instanceof Error
          ? cause.message
          : 'Unable to delete the article.',
      )
    } finally {
      setUpdatingArticleId(null)
    }
  }

  const totalPages = Math.ceil(total / PAGE_SIZE)

  return (
    <section className="space-y-6">
      <header className="flex flex-col justify-between gap-4 sm:flex-row sm:items-end">
        <div className="space-y-2">
          <p className="text-[10px] font-bold tracking-[0.15em] text-emerald-600 dark:text-emerald-400">
            ADMINISTRATION
          </p>
          <h1 className="text-2xl font-extrabold tracking-tight text-gray-950 dark:text-white">
            Article management
          </h1>
          <p className="text-sm text-gray-500 dark:text-gray-400">
            Create and maintain drafts, published stories, and archived articles.
          </p>
        </div>
        <Button
          type="button"
          onClick={() => {
            setEditingArticle(null)
            setForm(EMPTY_FORM)
            setIsFormOpen((open) => !open)
          }}
        >
          {isFormOpen && !editingArticle ? 'Close form' : 'New article'}
        </Button>
      </header>

      {isFormOpen && (
        <Card>
          <form onSubmit={submitArticle} className="space-y-4">
            <h2 className="text-lg font-bold text-gray-900 dark:text-white">
              {editingArticle ? 'Edit article' : 'Create article draft'}
            </h2>
            <div className="grid gap-4 sm:grid-cols-2">
              <label className="flex flex-col gap-1.5 text-sm font-semibold text-gray-700 dark:text-gray-200">
                Publisher
                <select
                  required
                  value={form.publisher_id}
                  onChange={(event) =>
                    setForm((current) => ({
                      ...current,
                      publisher_id: event.currentTarget.value,
                    }))
                  }
                  disabled={!publishers.length || updatingArticleId !== null}
                  className="min-h-11 rounded-lg border border-gray-200 bg-white px-3 text-sm text-gray-900 outline-none focus:border-emerald-500 dark:border-gray-700 dark:bg-gray-900 dark:text-white"
                >
                  <option value="">Select a publisher</option>
                  {publishers.map((publisher) => (
                    <option key={publisher.id} value={publisher.id}>
                      {publisher.name}
                    </option>
                  ))}
                </select>
              </label>
              <Input
                label="Language"
                name="article-language"
                value={form.language}
                onChange={(event) =>
                  setForm((current) => ({
                    ...current,
                    language: event.target.value,
                  }))
                }
                required
                minLength={2}
                maxLength={12}
                pattern="[a-z]{2,3}(-[A-Z]{2})?"
                disabled={updatingArticleId !== null}
              />
              <div className="flex flex-col gap-1.5 text-sm font-semibold text-gray-700 dark:text-gray-200">
                <label htmlFor="article-topics">Topics</label>
                <select
                  id="article-topics"
                  multiple
                  value={form.topic_ids}
                  onChange={(event) =>
                    setForm((current) => ({
                      ...current,
                      topic_ids: Array.from(
                        event.currentTarget.selectedOptions,
                        (option) => option.value,
                      ),
                    }))
                  }
                  disabled={updatingArticleId !== null}
                  aria-label="Article topics"
                  className="min-h-28 rounded-lg border border-gray-200 bg-white px-3 py-2 text-sm text-gray-900 outline-none focus:border-emerald-500 dark:border-gray-700 dark:bg-gray-900 dark:text-white"
                >
                  {topics.map((topic) => (
                    <option key={topic.id} value={topic.id}>
                      {topic.name}
                    </option>
                  ))}
                </select>
                <span className="text-xs font-normal text-gray-500 dark:text-gray-400">
                  Hold Ctrl or Command to select multiple topics.
                </span>
                {hasMoreTopics && (
                  <Button
                    type="button"
                    size="sm"
                    variant="ghost"
                    loading={loadingMoreTopics}
                    disabled={updatingArticleId !== null}
                    onClick={() => void loadMoreTopics()}
                  >
                    Load more topics
                  </Button>
                )}
              </div>
              <Input
                label="Title"
                name="article-title"
                value={form.title}
                onChange={(event) =>
                  setForm((current) => ({
                    ...current,
                    title: event.target.value,
                  }))
                }
                required
                minLength={5}
                maxLength={300}
                disabled={updatingArticleId !== null}
              />
              <Input
                label="Slug"
                name="article-slug"
                value={form.slug}
                onChange={(event) =>
                  setForm((current) => ({
                    ...current,
                    slug: event.target.value,
                  }))
                }
                required
                minLength={3}
                maxLength={350}
                pattern="[a-z0-9]+(-[a-z0-9]+)*"
                hint="Use lowercase letters, numbers, and hyphens."
                disabled={updatingArticleId !== null}
              />
              <Input
                label="Source URL"
                name="article-source-url"
                type="url"
                value={form.source_url}
                onChange={(event) =>
                  setForm((current) => ({
                    ...current,
                    source_url: event.target.value,
                  }))
                }
                disabled={updatingArticleId !== null}
              />
              <Input
                label="Image URL"
                name="article-image-url"
                type="url"
                value={form.image_url}
                onChange={(event) =>
                  setForm((current) => ({
                    ...current,
                    image_url: event.target.value,
                  }))
                }
                disabled={updatingArticleId !== null}
              />
            </div>
            <label className="flex flex-col gap-1.5 text-sm font-semibold text-gray-700 dark:text-gray-200">
              Summary
              <textarea
                value={form.summary}
                onChange={(event) =>
                  setForm((current) => ({
                    ...current,
                    summary: event.target.value,
                  }))
                }
                maxLength={2000}
                rows={3}
                disabled={updatingArticleId !== null}
                className="rounded-lg border border-gray-200 bg-white px-3 py-2 text-sm text-gray-900 outline-none focus:border-emerald-500 dark:border-gray-700 dark:bg-gray-900 dark:text-white"
              />
            </label>
            <label className="flex flex-col gap-1.5 text-sm font-semibold text-gray-700 dark:text-gray-200">
              Article content
              <textarea
                required
                value={form.content}
                onChange={(event) =>
                  setForm((current) => ({
                    ...current,
                    content: event.target.value,
                  }))
                }
                rows={8}
                disabled={updatingArticleId !== null}
                className="rounded-lg border border-gray-200 bg-white px-3 py-2 text-sm text-gray-900 outline-none focus:border-emerald-500 dark:border-gray-700 dark:bg-gray-900 dark:text-white"
              />
            </label>
            {!publishers.length && (
              <p role="status" className="text-sm text-amber-700 dark:text-amber-300">
                No active publishers are available. Add or activate a publisher
                before creating an article.
              </p>
            )}
            <div className="flex flex-wrap gap-2">
              <Button
                type="submit"
                loading={updatingArticleId === 'new' || Boolean(editingArticle && updatingArticleId === editingArticle.id)}
                disabled={!publishers.length || updatingArticleId !== null}
              >
                {editingArticle ? 'Save changes' : 'Create draft'}
              </Button>
              <Button
                type="button"
                variant="secondary"
                disabled={updatingArticleId !== null}
                onClick={resetForm}
              >
                Cancel
              </Button>
            </div>
          </form>
        </Card>
      )}

      <form
        onSubmit={submitSearch}
        className="flex flex-col gap-3 sm:flex-row"
        role="search"
      >
        <Input
          aria-label="Search managed articles"
          name="article-search"
          type="search"
          placeholder="Search title or summary"
          value={searchInput}
          onChange={(event) => setSearchInput(event.target.value)}
          maxLength={200}
        />
        <Button type="submit" size="sm" loading={isLoading}>
          Search
        </Button>
        <label className="flex min-h-10 items-center gap-2 text-sm text-gray-600 dark:text-gray-300">
          Status
          <select
            value={statusFilter}
            disabled={isLoading}
            onChange={(event) => {
              const nextStatus = ARTICLE_STATUSES.find(
                (status) => status === event.currentTarget.value,
              )
              setIsLoading(true)
              setPage(0)
              setStatusFilter(nextStatus ?? '')
            }}
            className="min-h-10 rounded-lg border border-gray-200 bg-white px-3 text-sm text-gray-900 outline-none focus:border-emerald-500 dark:border-gray-700 dark:bg-gray-900 dark:text-white"
          >
            <option value="">All statuses</option>
            {ARTICLE_STATUSES.map((status) => (
              <option key={status} value={status}>
                {status[0].toUpperCase() + status.slice(1)}
              </option>
            ))}
          </select>
        </label>
      </form>

      {isLoading ? (
        <Card>
          <p role="status" className="text-sm text-gray-500 dark:text-gray-400">
            Loading articles...
          </p>
        </Card>
      ) : hasLoadError ? (
        <div className="flex justify-center">
          <Button
            type="button"
            variant="secondary"
            size="sm"
            onClick={reloadArticles}
          >
            Try again
          </Button>
        </div>
      ) : articles.length > 0 ? (
        <>
          <Card padding="none" className="overflow-hidden">
            <div className="overflow-x-auto">
              <table className="w-full min-w-[900px] text-left text-sm">
                <thead className="bg-gray-50 text-xs uppercase tracking-wide text-gray-500 dark:bg-gray-900 dark:text-gray-400">
                  <tr>
                    <th scope="col" className="px-4 py-3">Article</th>
                    <th scope="col" className="px-4 py-3">Publisher</th>
                    <th scope="col" className="px-4 py-3">Status</th>
                    <th scope="col" className="px-4 py-3">Updated</th>
                    <th scope="col" className="px-4 py-3">Actions</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-gray-100 dark:divide-gray-800">
                  {articles.map((article) => (
                    <tr key={article.id}>
                      <td className="max-w-sm px-4 py-4">
                        <span className="block truncate font-semibold text-gray-900 dark:text-white">
                          {article.title}
                        </span>
                        <span className="mt-1 block truncate text-xs text-gray-500 dark:text-gray-400">
                          /{article.slug}
                        </span>
                      </td>
                      <td className="px-4 py-4 text-gray-600 dark:text-gray-300">
                        {article.publisher.name}
                      </td>
                      <td className="px-4 py-4">
                        <span className={`rounded-full px-2.5 py-1 text-xs font-semibold ${getStatusClass(article.status)}`}>
                          {article.status}
                        </span>
                      </td>
                      <td className="whitespace-nowrap px-4 py-4 text-xs text-gray-500 dark:text-gray-400">
                        {formatCreatedDate(article.updated_at)}
                      </td>
                      <td className="px-4 py-4">
                        <div className="flex flex-wrap gap-2">
                          {article.status !== 'archived' && (
                            <Button
                              type="button"
                              size="sm"
                              variant="secondary"
                              disabled={updatingArticleId !== null}
                              onClick={() => startEditing(article)}
                            >
                              Edit
                            </Button>
                          )}
                          {article.status !== 'published' && (
                            <Button
                              type="button"
                              size="sm"
                              disabled={updatingArticleId !== null}
                              loading={updatingArticleId === article.id}
                              onClick={() =>
                                void changeArticleStatus(article, 'publish')
                              }
                            >
                              {article.status === 'archived'
                                ? 'Republish'
                                : 'Publish'}
                            </Button>
                          )}
                          {article.status === 'published' && (
                            <Button
                              type="button"
                              size="sm"
                              variant="secondary"
                              disabled={updatingArticleId !== null}
                              loading={updatingArticleId === article.id}
                              onClick={() =>
                                void changeArticleStatus(article, 'archive')
                              }
                            >
                              Archive
                            </Button>
                          )}
                          {article.status !== 'published' && (
                            <Button
                              type="button"
                              size="sm"
                              variant="danger"
                              disabled={updatingArticleId !== null}
                              loading={updatingArticleId === article.id}
                              onClick={() => void deleteArticle(article)}
                            >
                              Delete
                            </Button>
                          )}
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </Card>
          {totalPages > 1 && (
            <nav
              aria-label="Article pages"
              className="flex flex-col items-center justify-between gap-3 border-t border-gray-200 pt-4 sm:flex-row dark:border-gray-800"
            >
              <p className="text-xs text-gray-500 dark:text-gray-400">
                Page {page + 1} of {totalPages}
              </p>
              <div className="flex gap-2">
                <Button
                  type="button"
                  size="sm"
                  variant="secondary"
                  disabled={page === 0 || isLoading}
                  onClick={() => {
                    setIsLoading(true)
                    setPage((current) => current - 1)
                  }}
                >
                  Previous
                </Button>
                <Button
                  type="button"
                  size="sm"
                  variant="secondary"
                  disabled={page + 1 >= totalPages || isLoading}
                  onClick={() => {
                    setIsLoading(true)
                    setPage((current) => current + 1)
                  }}
                >
                  Next
                </Button>
              </div>
            </nav>
          )}
        </>
      ) : (
        <p
          role="status"
          className="rounded-xl border border-dashed border-gray-300 p-8 text-center text-sm text-gray-500 dark:border-gray-700 dark:text-gray-400"
        >
          No articles match the selected filters.
        </p>
      )}
    </section>
  )
}

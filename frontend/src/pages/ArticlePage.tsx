import { useEffect, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { useToast } from '../context/ToastContext'
import { useAuth } from '../context/auth'
import { accountApi, aiApi, articleApi } from '../lib/api'
import type { Article } from '../types/article'
import type { ArticleIndexResponse, ArticleIntelligence } from '../types/ai'
import { Button, Icon } from '../components/ui'
import { Badge } from '../components/ui/Badge'

interface ArticleContentProps {
  slug: string
}

function formatPublishedDate(article: Article) {
  const date = new Date(article.published_at ?? article.created_at)

  if (Number.isNaN(date.getTime())) {
    return 'Date unavailable'
  }

  return new Intl.DateTimeFormat(undefined, {
    dateStyle: 'long',
  }).format(date)
}

function ArticleContent({ slug }: ArticleContentProps) {
  const { user } = useAuth()
  const showToast = useToast()
  const [article, setArticle] = useState<Article | null>(null)
  const [isLoading, setIsLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [reloadKey, setReloadKey] = useState(0)
  const [isBookmarked, setIsBookmarked] = useState<boolean | null>(null)
  const [isBookmarkStatusLoading, setIsBookmarkStatusLoading] = useState(true)
  const [bookmarkStatusError, setBookmarkStatusError] = useState<string | null>(
    null,
  )
  const [bookmarkRetryKey, setBookmarkRetryKey] = useState(0)
  const [isBookmarking, setIsBookmarking] = useState(false)
  const [intelligence, setIntelligence] =
    useState<ArticleIntelligence | null>(null)
  const [isAnalyzing, setIsAnalyzing] = useState(false)
  const [indexingResult, setIndexingResult] =
    useState<ArticleIndexResponse | null>(null)
  const [isIndexing, setIsIndexing] = useState(false)
  const [indexingStatusError, setIndexingStatusError] = useState<string | null>(
    null,
  )
  const [indexingStatusRetryKey, setIndexingStatusRetryKey] = useState(0)

  useEffect(() => {
    let isCurrentRequest = true

    articleApi
      .get(slug)
      .then((response) => {
        if (isCurrentRequest) {
          setArticle(response)
          setError(null)
        }
      })
      .catch((cause: unknown) => {
        if (isCurrentRequest) {
          const message =
            cause instanceof Error
              ? cause.message
              : 'Unable to load this article.'
          setError(message)
          showToast(message)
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
  }, [reloadKey, showToast, slug])

  useEffect(() => {
    if (!article) {
      return
    }

    let isCurrentRequest = true

    accountApi
      .recordArticleRead(article.id)
      .catch((cause: unknown) => {
        if (isCurrentRequest) {
          showToast(
            cause instanceof Error
              ? cause.message
              : 'Unable to record this article as read.',
          )
        }
      })

    return () => {
      isCurrentRequest = false
    }
  }, [article, showToast])

  useEffect(() => {
    if (!article) {
      return
    }

    let isCurrentRequest = true

    accountApi
      .bookmarkStatus(article.id)
      .then(({ is_bookmarked: saved }) => {
        if (isCurrentRequest) {
          setIsBookmarked(saved)
          setBookmarkStatusError(null)
        }
      })
      .catch((cause: unknown) => {
        if (isCurrentRequest) {
          const message =
            cause instanceof Error
              ? cause.message
              : "Unable to check this article's saved status."
          setBookmarkStatusError(message)
          showToast(message)
        }
      })
      .finally(() => {
        if (isCurrentRequest) {
          setIsBookmarkStatusLoading(false)
        }
      })

    return () => {
      isCurrentRequest = false
    }
  }, [article, bookmarkRetryKey, showToast])

  const indexingTaskId = indexingResult?.task_id
  const indexingStatus = indexingResult?.status

  useEffect(() => {
    if (
      !indexingTaskId ||
      (indexingStatus !== 'queued' && indexingStatus !== 'running')
    ) {
      return
    }

    let isCurrentRequest = true
    let timeout: number | undefined

    const checkStatus = async () => {
      try {
        const status = await aiApi.indexStatus(indexingTaskId)
        if (!isCurrentRequest) {
          return
        }

        setIndexingResult(status)
        setIndexingStatusError(null)
        if (status.status === 'queued' || status.status === 'running') {
          timeout = window.setTimeout(() => void checkStatus(), 2500)
        }
      } catch (cause: unknown) {
        if (isCurrentRequest) {
          setIndexingStatusError(
            cause instanceof Error
              ? cause.message
              : 'Unable to check article indexing status.',
          )
        }
      }
    }

    void checkStatus()

    return () => {
      isCurrentRequest = false
      if (timeout !== undefined) {
        window.clearTimeout(timeout)
      }
    }
  }, [indexingStatus, indexingStatusRetryKey, indexingTaskId])

  const retry = () => {
    setIsLoading(true)
    setError(null)
    setReloadKey((key) => key + 1)
  }

  const retryBookmarkStatus = () => {
    setIsBookmarkStatusLoading(true)
    setBookmarkStatusError(null)
    setBookmarkRetryKey((key) => key + 1)
  }

  const analyzeArticle = async () => {
    if (!article || isAnalyzing) {
      return
    }

    setIsAnalyzing(true)

    try {
      setIntelligence(await aiApi.analyzeArticle(article.id))
    } catch (cause: unknown) {
      showToast(
        cause instanceof Error
          ? cause.message
          : 'Unable to analyze this article.',
      )
    } finally {
      setIsAnalyzing(false)
    }
  }

  const queueIndexing = async () => {
    if (!article || isIndexing) {
      return
    }

    setIsIndexing(true)
    setIndexingStatusError(null)

    try {
      setIndexingResult(await aiApi.indexArticle(article.id))
    } catch (cause: unknown) {
      showToast(
        cause instanceof Error
          ? cause.message
          : 'Unable to queue this article for indexing.',
      )
    } finally {
      setIsIndexing(false)
    }
  }

  const retryIndexingStatus = () => {
    setIndexingStatusError(null)
    setIndexingStatusRetryKey((key) => key + 1)
  }

  const canManageIndex =
    user?.role === 'editor' || user?.role === 'admin'
  const indexingInProgress =
    indexingStatus === 'queued' || indexingStatus === 'running'

  const toggleBookmark = async () => {
    if (!article || isBookmarked === null || isBookmarking) {
      return
    }

    setIsBookmarking(true)

    try {
      if (isBookmarked) {
        await accountApi.removeBookmark(article.id)
      } else {
        await accountApi.saveBookmark(article.id)
      }

      setIsBookmarked(!isBookmarked)
    } catch (cause: unknown) {
      showToast(
        cause instanceof Error
          ? cause.message
          : 'Unable to update this bookmark.',
      )
    } finally {
      setIsBookmarking(false)
    }
  }

  return (
    <article className="mx-auto w-full max-w-4xl space-y-7">
      <Link
        to="/discover"
        className="inline-flex items-center gap-2 text-sm font-semibold text-gray-600 transition-colors hover:text-emerald-700 dark:text-gray-300 dark:hover:text-emerald-300"
      >
        <Icon name="chevron" size={15} className="rotate-180" />
        Back to Discover
      </Link>

      {isLoading ? (
        <div
          role="status"
          aria-label="Loading article"
          className="space-y-5"
        >
          <div className="h-4 w-32 animate-pulse rounded bg-gray-200 dark:bg-gray-800" />
          <div className="h-10 w-4/5 animate-pulse rounded bg-gray-200 dark:bg-gray-800" />
          <div className="h-5 w-2/3 animate-pulse rounded bg-gray-200 dark:bg-gray-800" />
          <div className="space-y-3 pt-6">
            <div className="h-4 animate-pulse rounded bg-gray-200 dark:bg-gray-800" />
            <div className="h-4 animate-pulse rounded bg-gray-200 dark:bg-gray-800" />
            <div className="h-4 w-5/6 animate-pulse rounded bg-gray-200 dark:bg-gray-800" />
          </div>
        </div>
      ) : error ? (
        <div className="flex justify-center">
          <Button
            variant="secondary"
            size="sm"
            onClick={retry}
          >
            Try again
          </Button>
        </div>
      ) : article ? (
        <>
          <header className="space-y-5 border-b border-gray-200 pb-7 dark:border-gray-800">
            <div className="flex flex-wrap gap-2">
              {article.topics.map((topic) => (
                <Link
                  key={topic.id}
                  to={`/discover?topic_id=${encodeURIComponent(topic.id)}`}
                  aria-label={`Discover more about ${topic.name}`}
                >
                  <Badge className="transition-colors hover:bg-emerald-100 hover:text-emerald-800 dark:hover:bg-emerald-950 dark:hover:text-emerald-300">
                    {topic.name}
                  </Badge>
                </Link>
              ))}
            </div>

            <h1 className="font-display text-3xl font-extrabold leading-tight tracking-tight text-gray-950 sm:text-4xl dark:text-white">
              {article.title}
            </h1>

            {article.summary && (
              <p className="text-lg leading-relaxed text-gray-600 dark:text-gray-300">
                {article.summary}
              </p>
            )}

            <div className="flex flex-col gap-3 text-sm text-gray-500 sm:flex-row sm:items-center sm:justify-between dark:text-gray-400">
              <span className="font-semibold text-gray-700 dark:text-gray-200">
                {article.publisher.name}
              </span>
              <time dateTime={article.published_at ?? article.created_at}>
                {formatPublishedDate(article)}
              </time>
            </div>

            <div className="space-y-2">
              {bookmarkStatusError ? (
                <div className="flex justify-start">
                  <Button
                    type="button"
                    size="sm"
                    variant="secondary"
                    onClick={retryBookmarkStatus}
                  >
                    Try again
                  </Button>
                </div>
              ) : (
                <Button
                  type="button"
                  size="sm"
                  variant="secondary"
                  aria-pressed={isBookmarked ?? false}
                  leftIcon={
                    <Icon
                      name="bookmark"
                      size={16}
                      filled={isBookmarked === true}
                      className={
                        isBookmarked
                          ? 'text-amber-500 dark:text-amber-400'
                          : undefined
                      }
                    />
                  }
                  loading={isBookmarkStatusLoading || isBookmarking}
                  disabled={isBookmarkStatusLoading || isBookmarked === null}
                  onClick={toggleBookmark}
                >
                  {isBookmarked ? 'Remove bookmark' : 'Save for later'}
                </Button>
              )}
            </div>

            <section className="space-y-3 border-t border-gray-200 pt-5 dark:border-gray-800">
              <div className="flex flex-wrap gap-2">
                <Button
                  type="button"
                  size="sm"
                  variant="secondary"
                  leftIcon={<Icon name="sparkles" size={16} />}
                  loading={isAnalyzing}
                  disabled={isAnalyzing}
                  onClick={() => void analyzeArticle()}
                >
                  Analyze with AI
                </Button>
                {canManageIndex && (
                  <Button
                    type="button"
                    size="sm"
                    variant="secondary"
                    loading={isIndexing || indexingInProgress}
                    disabled={isIndexing || indexingInProgress}
                    onClick={() => void queueIndexing()}
                  >
                    {indexingResult?.status === 'failed'
                      ? 'Retry indexing'
                      : indexingInProgress
                        ? 'Indexing in progress'
                        : 'Index for AI research'}
                  </Button>
                )}
                <Link
                  to="/ai-research"
                  className="inline-flex min-h-8 items-center gap-1 rounded-lg px-3 text-xs font-semibold text-emerald-700 transition-colors hover:bg-emerald-50 dark:text-emerald-300 dark:hover:bg-emerald-950/50"
                >
                  Open AI Research
                  <Icon name="arrow-up-right" size={14} />
                </Link>
              </div>

              {indexingResult && (
                <div className="space-y-2">
                  <p
                    role="status"
                    aria-live="polite"
                    className={`text-sm ${
                      indexingResult.status === 'failed'
                        ? 'text-red-700 dark:text-red-300'
                        : 'text-emerald-700 dark:text-emerald-300'
                    }`}
                  >
                    {indexingResult.message} Task ID: {indexingResult.task_id}
                  </p>
                  {indexingStatusError && (
                    <div className="flex flex-wrap items-center gap-3">
                      <p role="alert" className="text-sm text-red-700 dark:text-red-300">
                        {indexingStatusError}
                      </p>
                      <Button
                        type="button"
                        size="sm"
                        variant="secondary"
                        onClick={retryIndexingStatus}
                      >
                        Check status again
                      </Button>
                    </div>
                  )}
                </div>
              )}

              {intelligence && (
                <div className="space-y-4 rounded-xl border border-gray-200 bg-gray-50 p-4 dark:border-gray-800 dark:bg-gray-900">
                  <div>
                    <h2 className="font-bold text-gray-900 dark:text-white">
                      Article intelligence
                    </h2>
                    <p className="mt-1 text-sm leading-relaxed text-gray-600 dark:text-gray-300">
                      {intelligence.summary}
                    </p>
                  </div>

                  <div>
                    <h3 className="text-sm font-semibold text-gray-900 dark:text-white">
                      Key points
                    </h3>
                    <ul className="mt-2 list-inside list-disc space-y-1 text-sm text-gray-600 dark:text-gray-300">
                      {intelligence.key_points.map((point) => (
                        <li key={point}>{point}</li>
                      ))}
                    </ul>
                  </div>

                  <div className="flex flex-wrap gap-2">
                    {intelligence.topics.map((topic) => (
                      <Badge key={topic}>{topic}</Badge>
                    ))}
                  </div>

                  {intelligence.entities.length > 0 && (
                    <p className="text-xs text-gray-500 dark:text-gray-400">
                      Entities:{' '}
                      {intelligence.entities
                        .map(
                          (entity) =>
                            `${entity.name} (${entity.entity_type})`,
                        )
                        .join(', ')}
                    </p>
                  )}

                  <p className="text-xs text-gray-500 dark:text-gray-400">
                    Tone: {intelligence.sentiment} | Language:{' '}
                    {intelligence.language} | Confidence:{' '}
                    {Math.round(intelligence.confidence * 100)}%
                  </p>
                </div>
              )}
            </section>

            {article.source_url && (
              <a
                href={article.source_url}
                target="_blank"
                rel="noopener noreferrer"
                className="inline-flex items-center gap-1 text-sm font-semibold text-emerald-700 hover:text-emerald-800 dark:text-emerald-400 dark:hover:text-emerald-300"
              >
                Visit original source
                <Icon name="arrow-up-right" size={15} />
              </a>
            )}
          </header>

          <div className="whitespace-pre-wrap text-base leading-8 text-gray-700 dark:text-gray-300">
            {article.content}
          </div>
        </>
      ) : null}
    </article>
  )
}

export function ArticlePage() {
  const { slug } = useParams()
  const showToast = useToast()

  useEffect(() => {
    if (!slug) {
      showToast('The requested article could not be identified.')
    }
  }, [showToast, slug])

  if (!slug) {
    return null
  }

  return <ArticleContent key={slug} slug={slug} />
}

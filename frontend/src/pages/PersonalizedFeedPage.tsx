import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { useToast } from '../context/ToastContext'
import { StoryCard } from '../components/dashboard/StoryCard'
import { Button, EmptyState, Icon } from '../components/ui'
import { feedApi } from '../lib/api'
import type { Article } from '../types/article'

const PAGE_SIZE = 12

function getErrorMessage(cause: unknown) {
  return cause instanceof Error
    ? cause.message
    : 'Unable to load your personalized feed.'
}

function validateFeedCursor(hasMore: boolean, nextCursor: string | null) {
  if (hasMore && !nextCursor) {
    throw new Error('The feed has more stories but did not return a cursor.')
  }
}

export function PersonalizedFeedPage() {
  const showToast = useToast()
  const [articles, setArticles] = useState<Article[]>([])
  const [nextCursor, setNextCursor] = useState<string | null>(null)
  const [hasMore, setHasMore] = useState(false)
  const [isLoading, setIsLoading] = useState(true)
  const [isLoadingMore, setIsLoadingMore] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [loadMoreError, setLoadMoreError] = useState<string | null>(null)
  const [reloadKey, setReloadKey] = useState(0)

  useEffect(() => {
    let isCurrentRequest = true

    feedApi
      .list({ limit: PAGE_SIZE })
      .then((response) => {
        validateFeedCursor(response.has_more, response.next_cursor)

        if (isCurrentRequest) {
          setArticles(response.items)
          setNextCursor(response.next_cursor)
          setHasMore(response.has_more)
          setError(null)
        }
      })
      .catch((cause: unknown) => {
        if (isCurrentRequest) {
          const message = getErrorMessage(cause)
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
  }, [reloadKey, showToast])

  const loadMore = async () => {
    if (!hasMore || isLoadingMore) {
      return
    }

    if (!nextCursor) {
      const message = 'The feed has more stories but did not return a cursor.'
      setLoadMoreError(message)
      showToast(message)
      return
    }

    setIsLoadingMore(true)
    setLoadMoreError(null)

    try {
      const response = await feedApi.list({
        limit: PAGE_SIZE,
        cursor: nextCursor,
      })
      validateFeedCursor(response.has_more, response.next_cursor)
      setArticles((current) => [...current, ...response.items])
      setNextCursor(response.next_cursor)
      setHasMore(response.has_more)
    } catch (cause: unknown) {
      const message = getErrorMessage(cause)
      setLoadMoreError(message)
      showToast(message)
    } finally {
      setIsLoadingMore(false)
    }
  }

  const retryInitialLoad = () => {
    setIsLoading(true)
    setError(null)
    setReloadKey((key) => key + 1)
  }

  return (
    <section className="space-y-6">
      <header className="space-y-2">
        <p className="text-[10px] font-bold tracking-[0.15em] text-emerald-600 dark:text-emerald-400">
          YOUR PERSONALIZED BRIEFING
        </p>
        <h1 className="text-2xl font-extrabold tracking-tight text-gray-950 dark:text-white">
          For you
        </h1>
        <p className="max-w-2xl text-sm leading-relaxed text-gray-500 dark:text-gray-400">
          Stories ranked by recency and your followed topics. If you have not
          followed any topics yet, your feed starts with the latest articles.
        </p>
      </header>

      {isLoading ? (
        <div
          role="status"
          aria-label="Loading personalized feed"
          className="grid grid-cols-1 gap-4 md:grid-cols-2 xl:grid-cols-3"
        >
          {[0, 1, 2, 3, 4, 5].map((item) => (
            <div
              key={item}
              className="min-h-56 animate-pulse rounded-xl border border-gray-200 bg-white p-5 dark:border-gray-800 dark:bg-gray-900"
            >
              <div className="h-4 w-24 rounded bg-gray-200 dark:bg-gray-700" />
              <div className="mt-8 h-4 rounded bg-gray-200 dark:bg-gray-700" />
              <div className="mt-3 h-4 w-3/4 rounded bg-gray-200 dark:bg-gray-700" />
            </div>
          ))}
        </div>
      ) : error ? (
        <div className="flex justify-center">
          <Button
            variant="secondary"
            size="sm"
            onClick={retryInitialLoad}
          >
            Try again
          </Button>
        </div>
      ) : articles.length > 0 ? (
        <>
          <div className="grid grid-cols-1 gap-4 md:grid-cols-2 xl:grid-cols-3">
            {articles.map((article) => (
              <StoryCard key={article.id} article={article} />
            ))}
          </div>

          {hasMore && (
            <div className="flex justify-center">
              <Button
                variant="secondary"
                loading={isLoadingMore}
                onClick={loadMore}
              >
                {loadMoreError ? 'Retry loading more' : 'Load more stories'}
              </Button>
            </div>
          )}
        </>
      ) : (
        <EmptyState
          icon={<Icon name="sparkles" size={22} />}
          title="Your feed is empty for now"
          description="Explore the latest articles while new stories are added to your personalized feed."
          action={
            <Link
              to="/discover"
              className="inline-flex min-h-10 items-center rounded-lg bg-emerald-600 px-4 text-sm font-semibold text-white transition-colors hover:bg-emerald-700"
            >
              Discover stories
            </Link>
          }
        />
      )}
    </section>
  )
}

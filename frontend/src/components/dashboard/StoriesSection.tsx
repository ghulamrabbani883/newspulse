
import { useEffect, useState } from 'react'
import { useToast } from '../../context/ToastContext'
import type { Article } from '../../types/article'
import { articleApi } from '../../lib/api'
import { Button, Icon } from '../ui'
import { StoryCard } from './StoryCard'

interface StoriesSectionProps {
  onExploreAll: () => void
}

export function StoriesSection({ onExploreAll }: StoriesSectionProps) {
  const showToast = useToast()
  const [articles, setArticles] = useState<Article[]>([])
  const [isLoading, setIsLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [reloadKey, setReloadKey] = useState(0)

  useEffect(() => {
    let isCurrentRequest = true

    articleApi
      .list({ limit: 3 })
      .then(({ items }) => {
        if (isCurrentRequest) {
          setArticles(items)
          setError(null)
        }
      })
      .catch((cause: unknown) => {
        if (isCurrentRequest) {
          const message =
            cause instanceof Error
              ? cause.message
              : 'Unable to load the latest stories.'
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

  const retry = () => {
    setIsLoading(true)
    setError(null)
    setReloadKey((key) => key + 1)
  }

  return (
    <section className="space-y-5">
      <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
        <div>
          <span className="text-[10px] font-bold tracking-[0.15em] text-emerald-600 dark:text-emerald-400">
            YOUR DAILY READ
          </span>

          <h2 className="mt-1 text-xl font-bold text-gray-900 dark:text-gray-100">
            Latest stories
          </h2>

          <p className="mt-1 text-sm text-gray-500 dark:text-gray-400">
            Recent stories from publishers across NewsPulse.
          </p>
        </div>

        <Button
          variant="secondary"
          size="sm"
          onClick={onExploreAll}
          rightIcon={<Icon name="arrow-up-right" size={15} />}
        >
          Explore all
        </Button>
      </div>

      {isLoading ? (
        <div
          role="status"
          aria-label="Loading latest stories"
          className="grid grid-cols-1 gap-4 md:grid-cols-2 xl:grid-cols-3"
        >
          {[0, 1, 2].map((item) => (
            <div
              key={item}
              className="min-h-52 animate-pulse rounded-xl border border-gray-200 bg-white p-5 dark:border-gray-800 dark:bg-gray-900"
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
            onClick={retry}
          >
            Try again
          </Button>
        </div>
      ) : articles.length > 0 ? (
        <div className="grid grid-cols-1 gap-4 md:grid-cols-2 xl:grid-cols-3">
          {articles.map((article) => (
            <StoryCard key={article.id} article={article} />
          ))}
        </div>
      ) : (
        <p
          role="status"
          className="rounded-xl border border-dashed border-gray-300 p-8 text-center text-sm text-gray-500 dark:border-gray-700 dark:text-gray-400"
        >
          No stories are available right now.
        </p>
      )}
    </section>
  )
}

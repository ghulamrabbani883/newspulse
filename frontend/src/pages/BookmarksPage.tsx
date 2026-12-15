import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { useToast } from '../context/ToastContext'
import { Button, Icon } from '../components/ui'
import { StoryCard } from '../components/dashboard/StoryCard'
import { accountApi } from '../lib/api'
import type { Article } from '../types/article'

export function BookmarksPage() {
  const showToast = useToast()
  const [articles, setArticles] = useState<Article[]>([])
  const [isLoading, setIsLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [removingArticleId, setRemovingArticleId] = useState<string | null>(
    null,
  )
  const [reloadKey, setReloadKey] = useState(0)

  useEffect(() => {
    let isCurrentRequest = true

    accountApi
      .bookmarks()
      .then((response) => {
        if (isCurrentRequest) {
          setArticles(response)
          setError(null)
        }
      })
      .catch((cause: unknown) => {
        if (isCurrentRequest) {
          const message =
            cause instanceof Error
              ? cause.message
              : 'Unable to load your bookmarks.'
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

  const removeBookmark = async (articleId: string) => {
    setRemovingArticleId(articleId)

    try {
      await accountApi.removeBookmark(articleId)
      setArticles((current) =>
        current.filter((article) => article.id !== articleId),
      )
    } catch (cause: unknown) {
      showToast(
        cause instanceof Error
          ? cause.message
          : 'Unable to remove this bookmark.',
      )
    } finally {
      setRemovingArticleId(null)
    }
  }

  return (
    <section className="space-y-6">
      <header className="space-y-2">
        <p className="text-[10px] font-bold tracking-[0.15em] text-emerald-600 dark:text-emerald-400">
          SAVED FOR LATER
        </p>
        <h1 className="text-2xl font-extrabold tracking-tight text-gray-950 dark:text-white">
          Bookmarks
        </h1>
        <p className="max-w-2xl text-sm leading-relaxed text-gray-500 dark:text-gray-400">
          Articles you have saved from the reader.
        </p>
      </header>

      {isLoading ? (
        <div
          role="status"
          aria-label="Loading bookmarks"
          className="grid grid-cols-1 gap-4 md:grid-cols-2 xl:grid-cols-3"
        >
          {[0, 1, 2].map((item) => (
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
            onClick={retry}
          >
            Try again
          </Button>
        </div>
      ) : articles.length > 0 ? (
        <div className="grid grid-cols-1 gap-4 md:grid-cols-2 xl:grid-cols-3">
          {articles.map((article) => (
            <div key={article.id} className="space-y-2">
              <StoryCard article={article} />
              <Button
                type="button"
                size="sm"
                variant="ghost"
                loading={removingArticleId === article.id}
                disabled={
                  removingArticleId !== null &&
                  removingArticleId !== article.id
                }
                leftIcon={<Icon name="bookmark" size={15} />}
                onClick={() => removeBookmark(article.id)}
              >
                Remove bookmark
              </Button>
            </div>
          ))}
        </div>
      ) : (
        <div className="rounded-xl border border-dashed border-gray-300 p-8 text-center dark:border-gray-700">
          <Icon
            name="bookmark"
            size={24}
            className="mx-auto text-gray-400 dark:text-gray-500"
          />
          <p className="mt-3 text-sm text-gray-600 dark:text-gray-300">
            You have not saved any stories yet.
          </p>
          <Link
            to="/discover"
            className="mt-4 inline-flex min-h-8 items-center justify-center gap-2 rounded-lg border border-gray-200 bg-white px-3 text-xs font-semibold text-gray-700 transition-colors hover:bg-gray-50 dark:border-gray-700 dark:bg-gray-800 dark:text-gray-200 dark:hover:bg-gray-700"
          >
            Discover stories
            <Icon name="arrow-up-right" size={15} />
          </Link>
        </div>
      )}
    </section>
  )
}

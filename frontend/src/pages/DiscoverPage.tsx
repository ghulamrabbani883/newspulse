import { useEffect, useState, type FormEvent } from 'react'
import { useToast } from '../context/ToastContext'
import type { Article } from '../types/article'
import { articleApi } from '../lib/api'
import { StoryCard } from '../components/dashboard/StoryCard'
import { Button, Icon } from '../components/ui'

const PAGE_SIZE = 12

export function DiscoverPage() {
  const showToast = useToast()
  const [articles, setArticles] = useState<Article[]>([])
  const [searchInput, setSearchInput] = useState('')
  const [search, setSearch] = useState('')
  const [page, setPage] = useState(0)
  const [total, setTotal] = useState(0)
  const [isLoading, setIsLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [reloadKey, setReloadKey] = useState(0)

  useEffect(() => {
    let isCurrentRequest = true

    articleApi
      .list({
        limit: PAGE_SIZE,
        offset: page * PAGE_SIZE,
        search,
      })
      .then((response) => {
        if (isCurrentRequest) {
          setArticles(response.items)
          setTotal(response.total)
          setError(null)
        }
      })
      .catch((cause: unknown) => {
        if (isCurrentRequest) {
          const message =
            cause instanceof Error ? cause.message : 'Unable to load articles.'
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
  }, [page, reloadKey, search, showToast])

  const submitSearch = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    const nextSearch = searchInput.trim()

    if (nextSearch === search && page === 0) {
      return
    }

    setIsLoading(true)
    setError(null)
    setPage(0)
    setSearch(nextSearch)
  }

  const clearSearch = () => {
    setSearchInput('')

    if (search || page > 0) {
      setIsLoading(true)
      setError(null)
      setPage(0)
      setSearch('')
    }
  }

  const changePage = (nextPage: number) => {
    setIsLoading(true)
    setError(null)
    setPage(nextPage)
  }

  const retry = () => {
    setIsLoading(true)
    setError(null)
    setReloadKey((key) => key + 1)
  }

  const firstResult = total === 0 ? 0 : page * PAGE_SIZE + 1
  const lastResult = Math.min((page + 1) * PAGE_SIZE, total)
  const totalPages = Math.ceil(total / PAGE_SIZE)

  return (
    <section className="space-y-6">
      <header className="space-y-2">
        <p className="text-[10px] font-bold tracking-[0.15em] text-emerald-600 dark:text-emerald-400">
          THE NEWS THAT MATTERS
        </p>
        <h1 className="text-2xl font-extrabold tracking-tight text-gray-950 dark:text-white">
          Discover stories
        </h1>
        <p className="max-w-2xl text-sm leading-relaxed text-gray-500 dark:text-gray-400">
          Explore the latest published articles from across NewsPulse.
        </p>
      </header>

      <form
        onSubmit={submitSearch}
        className="flex flex-col gap-3 sm:flex-row"
        role="search"
      >
        <label className="flex min-h-11 flex-1 items-center gap-2 rounded-lg border border-gray-200 bg-white px-3 focus-within:border-emerald-500 dark:border-gray-700 dark:bg-gray-900">
          <Icon name="search" size={17} className="shrink-0 text-gray-400" />
          <input
            type="search"
            value={searchInput}
            onChange={(event) => setSearchInput(event.target.value)}
            maxLength={200}
            aria-label="Search articles"
            placeholder="Search titles and summaries..."
            className="w-full bg-transparent text-sm text-gray-900 outline-none placeholder:text-gray-400 dark:text-white"
          />
        </label>
        <div className="flex gap-2">
          <Button type="submit" size="sm" loading={isLoading}>
            Search
          </Button>
          {(search || searchInput) && (
            <Button
              type="button"
              size="sm"
              variant="secondary"
              onClick={clearSearch}
              disabled={isLoading}
            >
              Clear
            </Button>
          )}
        </div>
      </form>

      {isLoading ? (
        <div
          role="status"
          aria-label="Loading articles"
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
            onClick={retry}
          >
            Try again
          </Button>
        </div>
      ) : articles.length > 0 ? (
        <>
          <p
            aria-live="polite"
            className="text-xs text-gray-500 dark:text-gray-400"
          >
            Showing {firstResult.toLocaleString()}–
            {lastResult.toLocaleString()} of {total.toLocaleString()} articles
          </p>
          <div className="grid grid-cols-1 gap-4 md:grid-cols-2 xl:grid-cols-3">
            {articles.map((article) => (
              <StoryCard key={article.id} article={article} />
            ))}
          </div>
          <nav
            aria-label="Article pages"
            className="flex flex-col items-center justify-between gap-3 border-t border-gray-200 pt-4 sm:flex-row dark:border-gray-800"
          >
            <p className="text-xs text-gray-500 dark:text-gray-400">
              Page {(page + 1).toLocaleString()} of{' '}
              {totalPages.toLocaleString()}
            </p>
            <div className="flex gap-2">
              <Button
                type="button"
                size="sm"
                variant="secondary"
                disabled={isLoading || page === 0}
                onClick={() => changePage(page - 1)}
              >
                Previous
              </Button>
              <Button
                type="button"
                size="sm"
                variant="secondary"
                disabled={isLoading || page + 1 >= totalPages}
                onClick={() => changePage(page + 1)}
              >
                Next
              </Button>
            </div>
          </nav>
        </>
      ) : (
        <p
          role="status"
          className="rounded-xl border border-dashed border-gray-300 p-8 text-center text-sm text-gray-500 dark:border-gray-700 dark:text-gray-400"
        >
          {search
            ? `No articles matched "${search}". Try a different search.`
            : 'No published articles are available right now.'}
        </p>
      )}
    </section>
  )
}

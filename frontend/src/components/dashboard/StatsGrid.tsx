import { useEffect, useState } from 'react'
import { useToast } from '../../context/ToastContext'
import { accountApi } from '../../lib/api'
import type { AccountStats } from '../../types/account'
import { Button, Card, Icon } from '../ui'

const statCards = [
  {
    key: 'articles_read',
    label: 'Articles read',
    description: 'Unique articles you have opened.',
    icon: 'trending',
  },
  {
    key: 'topics_followed',
    label: 'Topics followed',
    description: 'Topics shaping your For you feed.',
    icon: 'compass',
  },
  {
    key: 'saved_stories',
    label: 'Saved stories',
    description: 'Articles bookmarked for later.',
    icon: 'bookmark',
  },
] as const satisfies ReadonlyArray<{
  key: keyof AccountStats
  label: string
  description: string
  icon: 'trending' | 'compass' | 'bookmark'
}>

export function StatsGrid() {
  const showToast = useToast()
  const [stats, setStats] = useState<AccountStats | null>(null)
  const [isLoading, setIsLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [reloadKey, setReloadKey] = useState(0)

  useEffect(() => {
    let isCurrentRequest = true

    accountApi
      .stats()
      .then((response) => {
        if (isCurrentRequest) {
          setStats(response)
          setError(null)
        }
      })
      .catch((cause: unknown) => {
        if (isCurrentRequest) {
          const message =
            cause instanceof Error
              ? cause.message
              : 'Unable to load your activity.'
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
    <section aria-label="Your activity">
      <div className="mb-4">
        <h2 className="text-base font-bold text-gray-900 dark:text-white">
          Your activity
        </h2>
        <p className="mt-1 text-xs text-gray-500 dark:text-gray-400">
          Based on your reading and saved stories
        </p>
      </div>

      {error ? (
        <div className="flex justify-center">
          <Button
            variant="secondary"
            size="sm"
            onClick={retry}
          >
            Try again
          </Button>
        </div>
      ) : (
        <div className="grid grid-cols-1 gap-3 md:grid-cols-3">
          {statCards.map((stat) => (
            <Card key={stat.key} padding="md" className="min-w-0">
              <div className="flex items-start justify-between gap-3">
                <div className="min-w-0">
                  <p className="truncate text-sm font-medium text-gray-500 dark:text-gray-400">
                    {stat.label}
                  </p>

                  {isLoading ? (
                    <div
                      role="status"
                      aria-label={`Loading ${stat.label.toLowerCase()}`}
                      className="mt-3 h-8 w-12 animate-pulse rounded bg-gray-200 dark:bg-gray-700"
                    />
                  ) : (
                    <p
                      aria-live="polite"
                      className="mt-2 font-display text-2xl font-extrabold tracking-tight text-gray-950 dark:text-white"
                    >
                      {stats?.[stat.key].toLocaleString() ?? 0}
                    </p>
                  )}
                </div>

                <span className="grid size-10 shrink-0 place-items-center rounded-xl bg-blue-50 text-blue-600 dark:bg-blue-950 dark:text-blue-400">
                  <Icon name={stat.icon} size={19} />
                </span>
              </div>

              {!isLoading && (
                <p className="mt-4 text-xs text-gray-400">
                  {stat.description}
                </p>
              )}
            </Card>
          ))}
        </div>
      )}
    </section>
  )
}

import { useEffect, useState } from 'react'
import { useToast } from '../context/ToastContext'
import { notificationsApi } from '../lib/api'
import type { UserNotification } from '../types/notification'
import { Button, Card } from '../components/ui'

const PAGE_SIZE = 20

interface NotificationsPageProps {
  onUnreadCountChange: (count: number) => void
}

function formatNotificationDate(value: string) {
  const date = new Date(value)

  if (Number.isNaN(date.getTime())) {
    return 'Date unavailable'
  }

  return new Intl.DateTimeFormat(undefined, {
    dateStyle: 'medium',
    timeStyle: 'short',
  }).format(date)
}

export function NotificationsPage({
  onUnreadCountChange,
}: NotificationsPageProps) {
  const showToast = useToast()
  const [notifications, setNotifications] = useState<UserNotification[]>([])
  const [unreadCount, setUnreadCount] = useState(0)
  const [total, setTotal] = useState(0)
  const [page, setPage] = useState(0)
  const [isLoading, setIsLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [markingNotificationId, setMarkingNotificationId] = useState<
    string | null
  >(null)
  const [isMarkingAll, setIsMarkingAll] = useState(false)
  const [reloadKey, setReloadKey] = useState(0)

  useEffect(() => {
    let isCurrentRequest = true

    Promise.all([
      notificationsApi.list({
        limit: PAGE_SIZE,
        offset: page * PAGE_SIZE,
      }),
      notificationsApi.unreadCount(),
    ])
      .then(([response, unread]) => {
        if (isCurrentRequest) {
          setNotifications(response.items)
          setTotal(response.total)
          setUnreadCount(unread.unread_count)
          onUnreadCountChange(unread.unread_count)
          setError(null)
        }
      })
      .catch((cause: unknown) => {
        if (isCurrentRequest) {
          const message =
            cause instanceof Error
              ? cause.message
              : 'Unable to load your notifications.'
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
  }, [onUnreadCountChange, page, reloadKey, showToast])

  const retry = () => {
    setIsLoading(true)
    setError(null)
    setReloadKey((key) => key + 1)
  }

  const markRead = async (notification: UserNotification) => {
    if (notification.is_read || markingNotificationId || isMarkingAll) {
      return
    }

    setMarkingNotificationId(notification.id)

    try {
      const updated = await notificationsApi.markRead(notification.id)
      setNotifications((current) =>
        current.map((item) => (item.id === updated.id ? updated : item)),
      )
      setUnreadCount((current) => Math.max(0, current - 1))
      onUnreadCountChange(Math.max(0, unreadCount - 1))
    } catch (cause: unknown) {
      showToast(
        cause instanceof Error
          ? cause.message
          : 'Unable to mark this notification as read.',
      )
    } finally {
      setMarkingNotificationId(null)
    }
  }

  const markAllRead = async () => {
    if (unreadCount === 0 || isMarkingAll || markingNotificationId) {
      return
    }

    setIsMarkingAll(true)

    try {
      await notificationsApi.markAllRead()
      setNotifications((current) =>
        current.map((notification) => ({
          ...notification,
          is_read: true,
        })),
      )
      setUnreadCount(0)
      onUnreadCountChange(0)
    } catch (cause: unknown) {
      showToast(
        cause instanceof Error
          ? cause.message
          : 'Unable to mark all notifications as read.',
      )
    } finally {
      setIsMarkingAll(false)
    }
  }

  const totalPages = Math.ceil(total / PAGE_SIZE)

  return (
    <section className="space-y-6">
      <header className="flex flex-col justify-between gap-4 sm:flex-row sm:items-end">
        <div className="space-y-2">
          <p className="text-[10px] font-bold tracking-[0.15em] text-emerald-600 dark:text-emerald-400">
            YOUR UPDATES
          </p>
          <h1 className="text-2xl font-extrabold tracking-tight text-gray-950 dark:text-white">
            Notifications
          </h1>
          <p className="text-sm leading-relaxed text-gray-500 dark:text-gray-400">
            {unreadCount.toLocaleString()} unread
          </p>
        </div>

        <Button
          type="button"
          size="sm"
          variant="secondary"
          loading={isMarkingAll}
          disabled={
            isLoading || unreadCount === 0 || markingNotificationId !== null
          }
          onClick={() => void markAllRead()}
        >
          Mark all as read
        </Button>
      </header>

      {isLoading ? (
        <div
          role="status"
          aria-label="Loading notifications"
          className="space-y-3"
        >
          {[0, 1, 2].map((item) => (
            <Card key={item} className="animate-pulse">
              <div className="h-4 w-2/3 rounded bg-gray-200 dark:bg-gray-700" />
              <div className="mt-3 h-3 w-full rounded bg-gray-200 dark:bg-gray-700" />
              <div className="mt-2 h-3 w-1/3 rounded bg-gray-200 dark:bg-gray-700" />
            </Card>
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
      ) : notifications.length > 0 ? (
        <>
          <div className="space-y-3">
            {notifications.map((notification) => (
              <Card
                key={notification.id}
                className={`flex flex-col gap-4 sm:flex-row sm:items-start sm:justify-between ${
                  notification.is_read
                    ? 'opacity-75'
                    : 'border-emerald-200 dark:border-emerald-900'
                }`}
              >
                <div className="min-w-0">
                  <div className="flex flex-wrap items-center gap-2">
                    <h2 className="font-semibold text-gray-900 dark:text-white">
                      {notification.title}
                    </h2>
                    {!notification.is_read && (
                      <span className="rounded-full bg-emerald-100 px-2 py-0.5 text-xs font-semibold text-emerald-800 dark:bg-emerald-950 dark:text-emerald-300">
                        New
                      </span>
                    )}
                  </div>
                  <p className="mt-2 text-sm leading-relaxed text-gray-600 dark:text-gray-300">
                    {notification.message}
                  </p>
                  <time
                    className="mt-3 block text-xs text-gray-400"
                    dateTime={notification.created_at}
                  >
                    {formatNotificationDate(notification.created_at)}
                  </time>
                </div>

                {!notification.is_read && (
                  <Button
                    type="button"
                    size="sm"
                    variant="secondary"
                    loading={markingNotificationId === notification.id}
                    disabled={markingNotificationId !== null || isMarkingAll}
                    onClick={() => void markRead(notification)}
                  >
                    Mark as read
                  </Button>
                )}
              </Card>
            ))}
          </div>

          {totalPages > 1 && (
            <nav
              aria-label="Notification pages"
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
          You do not have any notifications yet.
        </p>
      )}
    </section>
  )
}

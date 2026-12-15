import { useCallback, useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { useToast } from '../context/ToastContext'
import { useAuth } from '../context/auth'
import { accountApi, ApiError } from '../lib/api'
import type { AccountSession } from '../types/account'
import { Button, Card } from '../components/ui'
import { PasswordChangeForm } from '../components/account/PasswordChangeForm'

interface AccountSessionsPageProps {
  darkMode: boolean
}

function getErrorMessage(error: unknown) {
  return error instanceof ApiError
    ? error.message
    : 'Unable to update your sessions. Please try again.'
}

function formatDate(value: string) {
  return new Date(value).toLocaleString()
}

export function AccountSessionsPage({ darkMode }: AccountSessionsPageProps) {
  const { logout } = useAuth()
  const showToast = useToast()
  const [sessions, setSessions] = useState<AccountSession[]>([])
  const [isLoading, setIsLoading] = useState(true)
  const [loadingError, setLoadingError] = useState('')
  const [revokingSessionId, setRevokingSessionId] = useState<string | null>(null)
  const [isRevokingAll, setIsRevokingAll] = useState(false)

  const fetchSessions = useCallback(() => accountApi.sessions(), [])

  useEffect(() => {
    let active = true

    void fetchSessions()
      .then((result) => {
        if (active) setSessions(result)
      })
      .catch((error: unknown) => {
        if (active) {
          const message = getErrorMessage(error)
          setLoadingError(message)
          showToast(message)
        }
      })
      .finally(() => {
        if (active) setIsLoading(false)
      })

    return () => {
      active = false
    }
  }, [fetchSessions, showToast])

  async function retryLoadingSessions() {
    setLoadingError('')
    setIsLoading(true)

    try {
      setSessions(await fetchSessions())
    } catch (error) {
      const message = getErrorMessage(error)
      setLoadingError(message)
      showToast(message)
    } finally {
      setIsLoading(false)
    }
  }

  async function revokeSession(session: AccountSession) {
    setRevokingSessionId(session.id)

    try {
      await accountApi.revokeSession(session.id)

      if (session.is_current) {
        await logout()
        return
      }

      setSessions((current) =>
        current.filter((item) => item.id !== session.id),
      )
    } catch (error) {
      showToast(getErrorMessage(error))
    } finally {
      setRevokingSessionId(null)
    }
  }

  async function revokeAllSessions() {
    if (!window.confirm('Revoke every session and sign out now?')) return

    setIsRevokingAll(true)

    try {
      await accountApi.revokeAllSessions()
      await logout()
    } catch (error) {
      showToast(getErrorMessage(error))
    } finally {
      setIsRevokingAll(false)
    }
  }

  return (
    <main
      className={`${darkMode ? 'dark-theme' : ''} min-h-screen bg-gray-50 px-4 py-10 text-gray-900 dark:bg-gray-950 dark:text-gray-100 sm:px-6`}
    >
      <div className="mx-auto max-w-3xl">
        <Link
          to="/"
          className="text-sm font-semibold text-emerald-700 hover:text-emerald-800 dark:text-emerald-400 dark:hover:text-emerald-300"
        >
          Back to NewsPulse
        </Link>

        <header className="mt-8 flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between">
          <div>
            <p className="text-sm font-semibold text-emerald-700 dark:text-emerald-400">
              Account security
            </p>
            <h1 className="mt-1 font-display text-3xl font-extrabold tracking-tight">
              Account security
            </h1>
            <p className="mt-2 text-sm text-gray-500 dark:text-gray-400">
              Change your password and manage devices signed in to your
              account.
            </p>
          </div>

          <Button
            type="button"
            variant="danger"
            onClick={() => void revokeAllSessions()}
            loading={isRevokingAll}
            disabled={isLoading || sessions.length === 0 || isRevokingAll}
          >
            Sign out everywhere
          </Button>
        </header>

        <section aria-labelledby="change-password-heading" className="mt-8">
          <h2
            id="change-password-heading"
            className="text-xl font-bold text-gray-900 dark:text-white"
          >
            Change password
          </h2>
          <p className="mt-1 text-sm text-gray-500 dark:text-gray-400">
            Your password must be between 8 and 128 characters.
          </p>
          <div className="mt-3">
            <PasswordChangeForm />
          </div>
        </section>

        <section
          aria-labelledby="active-sessions-heading"
          className="mt-8 space-y-3"
        >
          <h2
            id="active-sessions-heading"
            className="text-xl font-bold text-gray-900 dark:text-white"
          >
            Active sessions
          </h2>
          {isLoading ? (
            <Card>
              <p role="status" className="text-sm text-gray-500 dark:text-gray-400">
                Loading active sessions...
              </p>
            </Card>
          ) : loadingError ? (
            <Card className="flex justify-center">
              <Button
                type="button"
                variant="secondary"
                className="mt-4"
                onClick={() => void retryLoadingSessions()}
              >
                Try again
              </Button>
            </Card>
          ) : sessions.length === 0 ? (
            <Card>
              <p className="text-sm text-gray-500 dark:text-gray-400">
                No active sessions were found.
              </p>
            </Card>
          ) : (
            sessions.map((session) => (
              <Card
                key={session.id}
                className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between"
              >
                <div>
                  <div className="flex flex-wrap items-center gap-2">
                    <h2 className="font-semibold">
                      {session.is_current ? 'This device' : 'Signed-in device'}
                    </h2>
                    {session.is_current && (
                      <span className="rounded-full bg-emerald-100 px-2 py-0.5 text-xs font-semibold text-emerald-800 dark:bg-emerald-950 dark:text-emerald-300">
                        Current session
                      </span>
                    )}
                  </div>
                  <p className="mt-1 text-sm text-gray-500 dark:text-gray-400">
                    Signed in {formatDate(session.created_at)}
                  </p>
                  <p className="text-sm text-gray-500 dark:text-gray-400">
                    Expires {formatDate(session.expires_at)}
                  </p>
                </div>

                <Button
                  type="button"
                  variant="secondary"
                  loading={revokingSessionId === session.id}
                  disabled={
                    revokingSessionId !== null ||
                    isRevokingAll
                  }
                  onClick={() => void revokeSession(session)}
                >
                  {session.is_current ? 'Sign out' : 'Revoke session'}
                </Button>
              </Card>
            ))
          )}
        </section>
      </div>
    </main>
  )
}

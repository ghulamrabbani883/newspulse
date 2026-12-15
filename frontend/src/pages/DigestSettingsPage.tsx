import { useEffect, useState } from 'react'
import { useToast } from '../context/ToastContext'
import { digestPreferencesApi } from '../lib/api'
import { Button, Card } from '../components/ui'

export function DigestSettingsPage() {
  const showToast = useToast()
  const [emailDigestEnabled, setEmailDigestEnabled] = useState(false)
  const [isLoading, setIsLoading] = useState(true)
  const [isSaving, setIsSaving] = useState(false)
  const [loadError, setLoadError] = useState<string | null>(null)
  const [savedMessage, setSavedMessage] = useState('')
  const [reloadKey, setReloadKey] = useState(0)

  useEffect(() => {
    let isCurrentRequest = true

    digestPreferencesApi
      .get()
      .then((preference) => {
        if (isCurrentRequest) {
          setEmailDigestEnabled(preference.email_digest_enabled)
          setLoadError(null)
        }
      })
      .catch((cause: unknown) => {
        if (isCurrentRequest) {
          const message =
            cause instanceof Error
              ? cause.message
              : 'Unable to load digest preferences.'
          setLoadError(message)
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
    setLoadError(null)
    setReloadKey((key) => key + 1)
  }

  const updatePreference = async (enabled: boolean) => {
    setIsSaving(true)
    setSavedMessage('')

    try {
      const preference = await digestPreferencesApi.update(enabled)
      setEmailDigestEnabled(preference.email_digest_enabled)
      setSavedMessage('Your email digest preference has been saved.')
    } catch (cause: unknown) {
      showToast(
        cause instanceof Error
          ? cause.message
          : 'Unable to save digest preferences.',
      )
    } finally {
      setIsSaving(false)
    }
  }

  return (
    <section className="mx-auto w-full max-w-3xl space-y-6">
      <header className="space-y-2">
        <p className="text-[10px] font-bold tracking-[0.15em] text-emerald-600 dark:text-emerald-400">
          ACCOUNT PREFERENCES
        </p>
        <h1 className="text-2xl font-extrabold tracking-tight text-gray-950 dark:text-white">
          Email digest
        </h1>
        <p className="max-w-2xl text-sm leading-relaxed text-gray-500 dark:text-gray-400">
          Choose whether to receive NewsPulse email digests.
        </p>
      </header>

      {isLoading ? (
        <Card>
          <p role="status" className="text-sm text-gray-500 dark:text-gray-400">
            Loading email preferences...
          </p>
        </Card>
      ) : loadError ? (
        <div className="flex justify-center">
          <Button
            type="button"
            size="sm"
            variant="secondary"
            onClick={retry}
          >
            Try again
          </Button>
        </div>
      ) : (
        <Card className="space-y-5">
          <label className="flex cursor-pointer items-start gap-3">
            <input
              type="checkbox"
              checked={emailDigestEnabled}
              disabled={isSaving}
              onChange={(event) =>
                void updatePreference(event.target.checked)
              }
              className="mt-1 size-4 accent-emerald-600"
            />
            <span>
              <span className="block font-semibold text-gray-900 dark:text-white">
                Send me email digests
              </span>
              <span className="mt-1 block text-sm text-gray-500 dark:text-gray-400">
                You can change this preference at any time.
              </span>
            </span>
          </label>

          {isSaving && (
            <p role="status" className="text-sm text-gray-500 dark:text-gray-400">
              Saving preference...
            </p>
          )}
          {savedMessage && (
            <p
              role="status"
              className="text-sm text-emerald-700 dark:text-emerald-300"
            >
              {savedMessage}
            </p>
          )}
        </Card>
      )}
    </section>
  )
}

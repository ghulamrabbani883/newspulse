import { useEffect, useState, type FormEvent } from 'react'
import { useToast } from '../context/ToastContext'
import { publisherApi } from '../lib/api'
import type {
  ArticlePublisher,
  PublisherCreatePayload,
} from '../types/article'
import { Button, Card, Input } from '../components/ui'

const PAGE_SIZE = 20

interface PublisherFormState {
  name: string
  slug: string
  description: string
  website_url: string
  logo_url: string
}

const EMPTY_FORM: PublisherFormState = {
  name: '',
  slug: '',
  description: '',
  website_url: '',
  logo_url: '',
}

export function PublisherManagementPage() {
  const showToast = useToast()
  const [publishers, setPublishers] = useState<ArticlePublisher[]>([])
  const [page, setPage] = useState(0)
  const [total, setTotal] = useState(0)
  const [isLoading, setIsLoading] = useState(true)
  const [hasLoadError, setHasLoadError] = useState(false)
  const [reloadKey, setReloadKey] = useState(0)
  const [isFormOpen, setIsFormOpen] = useState(false)
  const [editingPublisher, setEditingPublisher] =
    useState<ArticlePublisher | null>(null)
  const [form, setForm] = useState<PublisherFormState>(EMPTY_FORM)
  const [savingPublisher, setSavingPublisher] = useState(false)
  const [updatingPublisherId, setUpdatingPublisherId] = useState<string | null>(
    null,
  )

  useEffect(() => {
    let isCurrentRequest = true

    publisherApi
      .manage({ limit: PAGE_SIZE, offset: page * PAGE_SIZE })
      .then((response) => {
        if (isCurrentRequest) {
          setPublishers(response.items)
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
              : 'Unable to load publishers.',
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
  }, [page, reloadKey, showToast])

  const resetForm = () => {
    setForm(EMPTY_FORM)
    setEditingPublisher(null)
    setIsFormOpen(false)
  }

  const retry = () => {
    setIsLoading(true)
    setHasLoadError(false)
    setReloadKey((key) => key + 1)
  }

  const startEditing = (publisher: ArticlePublisher) => {
    setEditingPublisher(publisher)
    setForm({
      name: publisher.name,
      slug: publisher.slug,
      description: publisher.description ?? '',
      website_url: publisher.website_url ?? '',
      logo_url: publisher.logo_url ?? '',
    })
    setIsFormOpen(true)
  }

  const submitPublisher = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    const payload: PublisherCreatePayload = {
      name: form.name.trim(),
      slug: form.slug.trim(),
      description: form.description.trim() || null,
      website_url: form.website_url.trim() || null,
      logo_url: form.logo_url.trim() || null,
    }
    setSavingPublisher(true)

    try {
      if (editingPublisher) {
        await publisherApi.update(editingPublisher.id, payload)
      } else {
        await publisherApi.create(payload)
      }

      resetForm()
      setIsLoading(true)
      setPage(0)
      setReloadKey((key) => key + 1)
    } catch (cause: unknown) {
      showToast(
        cause instanceof Error
          ? cause.message
          : 'Unable to save this publisher.',
      )
    } finally {
      setSavingPublisher(false)
    }
  }

  const toggleActive = async (publisher: ArticlePublisher) => {
    setUpdatingPublisherId(publisher.id)

    try {
      const updated = await publisherApi.update(publisher.id, {
        is_active: !publisher.is_active,
      })
      setPublishers((current) =>
        current.map((item) => (item.id === updated.id ? updated : item)),
      )
    } catch (cause: unknown) {
      showToast(
        cause instanceof Error
          ? cause.message
          : 'Unable to update publisher status.',
      )
    } finally {
      setUpdatingPublisherId(null)
    }
  }

  const totalPages = Math.ceil(total / PAGE_SIZE)

  return (
    <section className="space-y-6">
      <header className="flex flex-col justify-between gap-4 sm:flex-row sm:items-end">
        <div className="space-y-2">
          <p className="text-[10px] font-bold tracking-[0.15em] text-emerald-600 dark:text-emerald-400">
            EDITORIAL
          </p>
          <h1 className="text-2xl font-extrabold tracking-tight text-gray-950 dark:text-white">
            Publisher management
          </h1>
          <p className="text-sm text-gray-500 dark:text-gray-400">
            {total.toLocaleString()} publisher{total === 1 ? '' : 's'}
          </p>
        </div>
        <Button
          type="button"
          onClick={() => {
            if (isFormOpen && !editingPublisher) {
              resetForm()
            } else {
              setEditingPublisher(null)
              setForm(EMPTY_FORM)
              setIsFormOpen(true)
            }
          }}
        >
          {isFormOpen && !editingPublisher ? 'Close form' : 'New publisher'}
        </Button>
      </header>

      {isFormOpen && (
        <Card>
          <form onSubmit={submitPublisher} className="space-y-4">
            <h2 className="text-lg font-bold text-gray-900 dark:text-white">
              {editingPublisher ? 'Edit publisher' : 'Create publisher'}
            </h2>
            <div className="grid gap-4 sm:grid-cols-2">
              <Input
                label="Name"
                name="publisher-name"
                value={form.name}
                onChange={(event) =>
                  setForm((current) => ({
                    ...current,
                    name: event.target.value,
                  }))
                }
                minLength={2}
                maxLength={150}
                required
                disabled={savingPublisher}
              />
              <Input
                label="Slug"
                name="publisher-slug"
                value={form.slug}
                onChange={(event) =>
                  setForm((current) => ({
                    ...current,
                    slug: event.target.value,
                  }))
                }
                minLength={2}
                maxLength={180}
                pattern="[a-z0-9]+(-[a-z0-9]+)*"
                hint="Use lowercase letters, numbers, and hyphens."
                required
                disabled={savingPublisher}
              />
              <Input
                label="Website URL"
                name="publisher-website-url"
                type="url"
                value={form.website_url}
                onChange={(event) =>
                  setForm((current) => ({
                    ...current,
                    website_url: event.target.value,
                  }))
                }
                maxLength={2048}
                disabled={savingPublisher}
              />
              <Input
                label="Logo URL"
                name="publisher-logo-url"
                type="url"
                value={form.logo_url}
                onChange={(event) =>
                  setForm((current) => ({
                    ...current,
                    logo_url: event.target.value,
                  }))
                }
                maxLength={2048}
                disabled={savingPublisher}
              />
            </div>
            <label className="flex flex-col gap-1.5 text-sm font-semibold text-gray-700 dark:text-gray-200">
              Description
              <textarea
                value={form.description}
                onChange={(event) =>
                  setForm((current) => ({
                    ...current,
                    description: event.target.value,
                  }))
                }
                disabled={savingPublisher}
                rows={3}
                className="rounded-lg border border-gray-200 bg-white px-3 py-2 text-sm text-gray-900 outline-none focus:border-emerald-500 dark:border-gray-700 dark:bg-gray-900 dark:text-white"
              />
            </label>
            <div className="flex flex-wrap gap-2">
              <Button type="submit" loading={savingPublisher}>
                {editingPublisher ? 'Save changes' : 'Create publisher'}
              </Button>
              <Button
                type="button"
                variant="secondary"
                disabled={savingPublisher}
                onClick={resetForm}
              >
                Cancel
              </Button>
            </div>
          </form>
        </Card>
      )}

      {isLoading ? (
        <Card>
          <p role="status" className="text-sm text-gray-500 dark:text-gray-400">
            Loading publishers...
          </p>
        </Card>
      ) : hasLoadError ? (
        <div className="flex justify-center">
          <Button
            type="button"
            variant="secondary"
            size="sm"
            onClick={retry}
          >
            Try again
          </Button>
        </div>
      ) : publishers.length > 0 ? (
        <>
          <div className="space-y-3">
            {publishers.map((publisher) => (
              <Card
                key={publisher.id}
                className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between"
              >
                <div className="min-w-0">
                  <div className="flex flex-wrap items-center gap-2">
                    <h2 className="font-semibold text-gray-900 dark:text-white">
                      {publisher.name}
                    </h2>
                    <span
                      className={`rounded-full px-2.5 py-1 text-xs font-semibold ${
                        publisher.is_active
                          ? 'bg-emerald-100 text-emerald-800 dark:bg-emerald-950 dark:text-emerald-300'
                          : 'bg-gray-100 text-gray-600 dark:bg-gray-800 dark:text-gray-300'
                      }`}
                    >
                      {publisher.is_active ? 'Active' : 'Inactive'}
                    </span>
                  </div>
                  <p className="mt-1 truncate text-sm text-gray-500 dark:text-gray-400">
                    /{publisher.slug}
                    {publisher.website_url ? ` · ${publisher.website_url}` : ''}
                  </p>
                  {publisher.description && (
                    <p className="mt-2 text-sm text-gray-500 dark:text-gray-400">
                      {publisher.description}
                    </p>
                  )}
                </div>
                <div className="flex shrink-0 gap-2">
                  <Button
                    type="button"
                    size="sm"
                    variant="secondary"
                    disabled={updatingPublisherId !== null || savingPublisher}
                    onClick={() => startEditing(publisher)}
                  >
                    Edit
                  </Button>
                  <Button
                    type="button"
                    size="sm"
                    variant={publisher.is_active ? 'danger' : 'primary'}
                    loading={updatingPublisherId === publisher.id}
                    disabled={updatingPublisherId !== null || savingPublisher}
                    onClick={() => void toggleActive(publisher)}
                  >
                    {publisher.is_active ? 'Deactivate' : 'Activate'}
                  </Button>
                </div>
              </Card>
            ))}
          </div>
          {totalPages > 1 && (
            <nav
              aria-label="Publisher pages"
              className="flex items-center justify-between border-t border-gray-200 pt-4 dark:border-gray-800"
            >
              <p className="text-xs text-gray-500 dark:text-gray-400">
                Page {page + 1} of {totalPages}
              </p>
              <div className="flex gap-2">
                <Button
                  type="button"
                  size="sm"
                  variant="secondary"
                  disabled={page === 0 || updatingPublisherId !== null}
                  onClick={() => setPage((current) => current - 1)}
                >
                  Previous
                </Button>
                <Button
                  type="button"
                  size="sm"
                  variant="secondary"
                  disabled={
                    page + 1 >= totalPages || updatingPublisherId !== null
                  }
                  onClick={() => setPage((current) => current + 1)}
                >
                  Next
                </Button>
              </div>
            </nav>
          )}
        </>
      ) : (
        <Card>
          <p role="status" className="text-center text-sm text-gray-500 dark:text-gray-400">
            No publishers have been created yet.
          </p>
        </Card>
      )}
    </section>
  )
}

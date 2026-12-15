import { useEffect, useState, type FormEvent } from 'react'
import { useAuth } from '../context/auth'
import { useToast } from '../context/ToastContext'
import { topicApi, topicPreferencesApi } from '../lib/api'
import type { Topic, TopicCreatePayload } from '../types/topic'
import { Button, Card, Input } from '../components/ui'

const PAGE_SIZE = 50

interface TopicFormState {
  name: string
  slug: string
  description: string
}

const EMPTY_FORM: TopicFormState = {
  name: '',
  slug: '',
  description: '',
}

export function TopicsPage() {
  const { user } = useAuth()
  const showToast = useToast()
  const canManageTopics = user?.role === 'editor' || user?.role === 'admin'
  const [topics, setTopics] = useState<Topic[]>([])
  const [followedTopicIds, setFollowedTopicIds] = useState<Set<string>>(
    new Set(),
  )
  const [searchInput, setSearchInput] = useState('')
  const [search, setSearch] = useState('')
  const [page, setPage] = useState(0)
  const [hasMore, setHasMore] = useState(false)
  const [isLoading, setIsLoading] = useState(true)
  const [hasLoadError, setHasLoadError] = useState(false)
  const [reloadKey, setReloadKey] = useState(0)
  const [isFormOpen, setIsFormOpen] = useState(false)
  const [editingTopic, setEditingTopic] = useState<Topic | null>(null)
  const [form, setForm] = useState<TopicFormState>(EMPTY_FORM)
  const [savingTopic, setSavingTopic] = useState(false)
  const [updatingTopicId, setUpdatingTopicId] = useState<string | null>(null)

  useEffect(() => {
    let isCurrentRequest = true

    Promise.all([
      topicApi.list({
        limit: PAGE_SIZE + 1,
        offset: page * PAGE_SIZE,
        search: search || undefined,
      }),
      topicPreferencesApi.list(),
    ])
      .then(([topicResponse, followedTopics]) => {
        if (isCurrentRequest) {
          setTopics(topicResponse.slice(0, PAGE_SIZE))
          setHasMore(topicResponse.length > PAGE_SIZE)
          setFollowedTopicIds(
            new Set(followedTopics.map((topic) => topic.id)),
          )
          setHasLoadError(false)
        }
      })
      .catch((cause: unknown) => {
        if (isCurrentRequest) {
          setHasLoadError(true)
          showToast(
            cause instanceof Error
              ? cause.message
              : 'Unable to load topics.',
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
  }, [page, reloadKey, search, showToast])

  const resetForm = () => {
    setForm(EMPTY_FORM)
    setEditingTopic(null)
    setIsFormOpen(false)
  }

  const startEditing = (topic: Topic) => {
    setEditingTopic(topic)
    setForm({
      name: topic.name,
      slug: topic.slug,
      description: topic.description ?? '',
    })
    setIsFormOpen(true)
  }

  const retry = () => {
    setIsLoading(true)
    setHasLoadError(false)
    setReloadKey((key) => key + 1)
  }

  const submitSearch = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    const nextSearch = searchInput.trim()
    if (nextSearch === search && page === 0) {
      return
    }

    setIsLoading(true)
    setHasLoadError(false)
    setPage(0)
    setSearch(nextSearch)
  }

  const toggleFollow = async (topic: Topic) => {
    const isFollowed = followedTopicIds.has(topic.id)
    setUpdatingTopicId(topic.id)

    try {
      if (isFollowed) {
        await topicPreferencesApi.unfollow(topic.id)
        setFollowedTopicIds((current) => {
          const next = new Set(current)
          next.delete(topic.id)
          return next
        })
      } else {
        await topicPreferencesApi.follow(topic.id)
        setFollowedTopicIds((current) => new Set(current).add(topic.id))
      }
    } catch (cause: unknown) {
      showToast(
        cause instanceof Error
          ? cause.message
          : 'Unable to update your followed topics.',
      )
    } finally {
      setUpdatingTopicId(null)
    }
  }

  const submitTopic = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    const payload: TopicCreatePayload = {
      name: form.name.trim(),
      slug: form.slug.trim(),
      description: form.description.trim() || null,
    }
    setSavingTopic(true)

    try {
      if (editingTopic) {
        await topicApi.update(editingTopic.id, payload)
      } else {
        await topicApi.create(payload)
      }

      resetForm()
      setIsLoading(true)
      setPage(0)
      setReloadKey((key) => key + 1)
    } catch (cause: unknown) {
      showToast(
        cause instanceof Error ? cause.message : 'Unable to save this topic.',
      )
    } finally {
      setSavingTopic(false)
    }
  }

  return (
    <section className="space-y-6">
      <header className="flex flex-col justify-between gap-4 sm:flex-row sm:items-end">
        <div className="space-y-2">
          <p className="text-[10px] font-bold tracking-[0.15em] text-emerald-600 dark:text-emerald-400">
            PERSONALIZE YOUR NEWS
          </p>
          <h1 className="text-2xl font-extrabold tracking-tight text-gray-950 dark:text-white">
            Topics
          </h1>
          <p className="max-w-2xl text-sm leading-relaxed text-gray-500 dark:text-gray-400">
            Follow topics to shape your For you feed and the stories you hear
            about.
          </p>
          <p className="text-xs font-medium text-emerald-700 dark:text-emerald-300">
            Following {followedTopicIds.size} topic
            {followedTopicIds.size === 1 ? '' : 's'}
          </p>
        </div>
        {canManageTopics && (
          <Button
            type="button"
            onClick={() => {
              if (isFormOpen && !editingTopic) {
                resetForm()
              } else {
                setEditingTopic(null)
                setForm(EMPTY_FORM)
                setIsFormOpen(true)
              }
            }}
          >
            {isFormOpen && !editingTopic ? 'Close form' : 'New topic'}
          </Button>
        )}
      </header>

      {isFormOpen && canManageTopics && (
        <Card>
          <form onSubmit={submitTopic} className="space-y-4">
            <h2 className="text-lg font-bold text-gray-900 dark:text-white">
              {editingTopic ? 'Edit topic' : 'Create topic'}
            </h2>
            <div className="grid gap-4 sm:grid-cols-2">
              <Input
                label="Name"
                name="topic-name"
                value={form.name}
                onChange={(event) =>
                  setForm((current) => ({
                    ...current,
                    name: event.target.value,
                  }))
                }
                minLength={2}
                maxLength={100}
                required
                disabled={savingTopic}
              />
              <Input
                label="Slug"
                name="topic-slug"
                value={form.slug}
                onChange={(event) =>
                  setForm((current) => ({
                    ...current,
                    slug: event.target.value,
                  }))
                }
                minLength={2}
                maxLength={120}
                pattern="[a-z0-9]+(-[a-z0-9]+)*"
                hint="Use lowercase letters, numbers, and hyphens."
                required
                disabled={savingTopic}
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
                rows={3}
                disabled={savingTopic}
                className="rounded-lg border border-gray-200 bg-white px-3 py-2 text-sm text-gray-900 outline-none focus:border-emerald-500 dark:border-gray-700 dark:bg-gray-900 dark:text-white"
              />
            </label>
            <div className="flex flex-wrap gap-2">
              <Button type="submit" loading={savingTopic}>
                {editingTopic ? 'Save changes' : 'Create topic'}
              </Button>
              <Button
                type="button"
                variant="secondary"
                disabled={savingTopic}
                onClick={resetForm}
              >
                Cancel
              </Button>
            </div>
          </form>
        </Card>
      )}

      <form
        onSubmit={submitSearch}
        className="flex flex-col items-end gap-3 sm:flex-row"
      >
        <div className="w-full flex-1">
          <Input
            label="Find a topic"
            name="topic-search"
            type="search"
            value={searchInput}
            onChange={(event) => setSearchInput(event.target.value)}
            placeholder="Search topics..."
            maxLength={100}
          />
        </div>
        <Button type="submit" variant="secondary" disabled={isLoading}>
          Search
        </Button>
      </form>

      {isLoading ? (
        <Card>
          <p role="status" className="text-sm text-gray-500 dark:text-gray-400">
            Loading topics...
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
      ) : (
        <>
          {topics.length > 0 ? (
            <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
              {topics.map((topic) => {
                const isFollowed = followedTopicIds.has(topic.id)
                return (
                  <Card key={topic.id} className="flex flex-col gap-4">
                    <div>
                      <h2 className="font-semibold text-gray-900 dark:text-white">
                        {topic.name}
                      </h2>
                      {topic.description && (
                        <p className="mt-2 text-sm leading-relaxed text-gray-500 dark:text-gray-400">
                          {topic.description}
                        </p>
                      )}
                    </div>
                    <div className="mt-auto flex flex-wrap gap-2">
                      <Button
                        type="button"
                        size="sm"
                        variant={isFollowed ? 'primary' : 'secondary'}
                        aria-pressed={isFollowed}
                        aria-label={
                          isFollowed
                            ? `Unfollow ${topic.name}`
                            : `Follow ${topic.name}`
                        }
                        loading={updatingTopicId === topic.id}
                        disabled={updatingTopicId !== null}
                        onClick={() => void toggleFollow(topic)}
                      >
                        {isFollowed ? 'Following' : 'Follow'}
                      </Button>
                      {canManageTopics && (
                        <Button
                          type="button"
                          size="sm"
                          variant="ghost"
                          disabled={updatingTopicId !== null || savingTopic}
                          onClick={() => startEditing(topic)}
                        >
                          Edit
                        </Button>
                      )}
                    </div>
                  </Card>
                )
              })}
            </div>
          ) : (
            <Card>
              <p
                role="status"
                className="text-center text-sm text-gray-500 dark:text-gray-400"
              >
                {search
                  ? 'No topics match your search.'
                  : 'No topics are available yet.'}
              </p>
            </Card>
          )}
          {(page > 0 || hasMore) && (
            <nav
              aria-label="Topic pages"
              className="flex items-center justify-between border-t border-gray-200 pt-4 dark:border-gray-800"
            >
              <p className="text-xs text-gray-500 dark:text-gray-400">
                Page {page + 1}
              </p>
              <div className="flex gap-2">
                <Button
                  type="button"
                  size="sm"
                  variant="secondary"
                  disabled={
                    page === 0 || isLoading || updatingTopicId !== null
                  }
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
                  disabled={
                    !hasMore || isLoading || updatingTopicId !== null
                  }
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
      )}
    </section>
  )
}

import { useEffect, useState } from 'react'
import { useToast } from '../context/ToastContext'
import { adminApi } from '../lib/api'
import { useAuth } from '../context/auth'
import type { AdminUser } from '../types/admin'
import type { UserRole } from '../types/auth'
import { Button, Card } from '../components/ui'

const PAGE_SIZE = 25
const USER_ROLES: UserRole[] = ['member', 'editor', 'admin']

function formatCreatedDate(value: string) {
  const date = new Date(value)

  if (Number.isNaN(date.getTime())) {
    return 'Date unavailable'
  }

  return new Intl.DateTimeFormat(undefined, {
    dateStyle: 'medium',
  }).format(date)
}

export function AdminUsersPage() {
  const { user: currentUser } = useAuth()
  const showToast = useToast()
  const [users, setUsers] = useState<AdminUser[]>([])
  const [roleFilter, setRoleFilter] = useState<UserRole | ''>('')
  const [page, setPage] = useState(0)
  const [total, setTotal] = useState(0)
  const [isLoading, setIsLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [updatingUserId, setUpdatingUserId] = useState<string | null>(null)
  const [reloadKey, setReloadKey] = useState(0)

  useEffect(() => {
    let isCurrentRequest = true

    adminApi
      .users({
        limit: PAGE_SIZE,
        offset: page * PAGE_SIZE,
        role: roleFilter || undefined,
      })
      .then((response) => {
        if (isCurrentRequest) {
          setUsers(response.items)
          setTotal(response.total)
          setError(null)
        }
      })
      .catch((cause: unknown) => {
        if (isCurrentRequest) {
          const message =
            cause instanceof Error ? cause.message : 'Unable to load users.'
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
  }, [page, reloadKey, roleFilter, showToast])

  const retry = () => {
    setIsLoading(true)
    setError(null)
    setReloadKey((key) => key + 1)
  }

  const updateRole = async (target: AdminUser, role: UserRole) => {
    if (target.id === currentUser?.id || target.role === role) {
      return
    }

    setUpdatingUserId(target.id)

    try {
      const updated = await adminApi.updateUserRole(target.id, role)
      setUsers((current) =>
        current.map((item) => (item.id === updated.id ? updated : item)),
      )
    } catch (cause: unknown) {
      showToast(
        cause instanceof Error ? cause.message : 'Unable to update user role.',
      )
    } finally {
      setUpdatingUserId(null)
    }
  }

  const updateStatus = async (target: AdminUser) => {
    if (target.id === currentUser?.id || updatingUserId) {
      return
    }

    const nextStatus = !target.is_active

    if (
      !nextStatus &&
      !window.confirm(
        `Deactivate ${target.email}? Their active sessions will be revoked.`,
      )
    ) {
      return
    }

    setUpdatingUserId(target.id)

    try {
      const updated = await adminApi.updateUserStatus(target.id, nextStatus)
      setUsers((current) =>
        current.map((item) => (item.id === updated.id ? updated : item)),
      )
    } catch (cause: unknown) {
      showToast(
        cause instanceof Error
          ? cause.message
          : 'Unable to update account status.',
      )
    } finally {
      setUpdatingUserId(null)
    }
  }

  const totalPages = Math.ceil(total / PAGE_SIZE)

  return (
    <section className="space-y-6">
      <header className="flex flex-col justify-between gap-4 sm:flex-row sm:items-end">
        <div className="space-y-2">
          <p className="text-[10px] font-bold tracking-[0.15em] text-emerald-600 dark:text-emerald-400">
            ADMINISTRATION
          </p>
          <h1 className="text-2xl font-extrabold tracking-tight text-gray-950 dark:text-white">
            User management
          </h1>
          <p className="text-sm text-gray-500 dark:text-gray-400">
            {total.toLocaleString()} user{total === 1 ? '' : 's'}
          </p>
        </div>

        <label className="flex flex-col gap-1 text-xs font-medium text-gray-600 dark:text-gray-300">
          Filter by role
          <select
            value={roleFilter}
            disabled={isLoading}
            onChange={(event) => {
              setIsLoading(true)
              setPage(0)
              const nextRole = USER_ROLES.find(
                (role) => role === event.currentTarget.value,
              )
              setRoleFilter(nextRole ?? '')
            }}
            className="min-h-10 rounded-lg border border-gray-200 bg-white px-3 text-sm text-gray-900 outline-none focus:border-emerald-500 dark:border-gray-700 dark:bg-gray-900 dark:text-white"
          >
            <option value="">All roles</option>
            {USER_ROLES.map((role) => (
              <option key={role} value={role}>
                {role[0].toUpperCase() + role.slice(1)}
              </option>
            ))}
          </select>
        </label>
      </header>

      {isLoading ? (
        <Card>
          <p role="status" className="text-sm text-gray-500 dark:text-gray-400">
            Loading users...
          </p>
        </Card>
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
      ) : users.length > 0 ? (
        <>
          <Card padding="none" className="overflow-hidden">
            <div className="overflow-x-auto">
              <table className="w-full min-w-[780px] text-left text-sm">
                <thead className="bg-gray-50 text-xs uppercase tracking-wide text-gray-500 dark:bg-gray-900 dark:text-gray-400">
                  <tr>
                    <th scope="col" className="px-4 py-3">
                      User
                    </th>
                    <th scope="col" className="px-4 py-3">
                      Role
                    </th>
                    <th scope="col" className="px-4 py-3">
                      Status
                    </th>
                    <th scope="col" className="px-4 py-3">
                      Joined
                    </th>
                    <th scope="col" className="px-4 py-3">
                      Actions
                    </th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-gray-100 dark:divide-gray-800">
                  {users.map((target) => {
                    const isCurrentUser = target.id === currentUser?.id

                    return (
                      <tr key={target.id}>
                        <td className="px-4 py-4">
                          <span className="block font-semibold text-gray-900 dark:text-white">
                            {target.display_name || 'Unnamed user'}
                            {isCurrentUser && (
                              <span className="ml-2 text-xs font-normal text-gray-400">
                                (you)
                              </span>
                            )}
                          </span>
                          <span className="mt-1 block text-xs text-gray-500 dark:text-gray-400">
                            {target.email}
                          </span>
                          {!target.is_verified && (
                            <span className="mt-1 block text-xs text-amber-700 dark:text-amber-300">
                              Email not verified
                            </span>
                          )}
                        </td>
                        <td className="px-4 py-4">
                          <label className="sr-only" htmlFor={`role-${target.id}`}>
                            Role for {target.email}
                          </label>
                          <select
                            id={`role-${target.id}`}
                            value={target.role}
                            disabled={isCurrentUser || updatingUserId !== null}
                            onChange={(event) => {
                              const nextRole = USER_ROLES.find(
                                (role) => role === event.currentTarget.value,
                              )
                              if (nextRole) {
                                void updateRole(target, nextRole)
                              }
                            }}
                            className="min-h-9 rounded-lg border border-gray-200 bg-white px-2 text-sm text-gray-900 outline-none focus:border-emerald-500 disabled:opacity-60 dark:border-gray-700 dark:bg-gray-900 dark:text-white"
                          >
                            {USER_ROLES.map((role) => (
                              <option key={role} value={role}>
                                {role}
                              </option>
                            ))}
                          </select>
                        </td>
                        <td className="px-4 py-4">
                          <span
                            className={`rounded-full px-2.5 py-1 text-xs font-semibold ${
                              target.is_active
                                ? 'bg-emerald-100 text-emerald-800 dark:bg-emerald-950 dark:text-emerald-300'
                                : 'bg-gray-100 text-gray-600 dark:bg-gray-800 dark:text-gray-300'
                            }`}
                          >
                            {target.is_active ? 'Active' : 'Inactive'}
                          </span>
                        </td>
                        <td className="whitespace-nowrap px-4 py-4 text-xs text-gray-500 dark:text-gray-400">
                          {formatCreatedDate(target.created_at)}
                        </td>
                        <td className="px-4 py-4">
                          <Button
                            type="button"
                            size="sm"
                            variant={target.is_active ? 'danger' : 'secondary'}
                            loading={updatingUserId === target.id}
                            disabled={isCurrentUser || updatingUserId !== null}
                            onClick={() => void updateStatus(target)}
                          >
                            {target.is_active ? 'Deactivate' : 'Activate'}
                          </Button>
                        </td>
                      </tr>
                    )
                  })}
                </tbody>
              </table>
            </div>
          </Card>

          {totalPages > 1 && (
            <nav
              aria-label="User pages"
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
          No users match this role filter.
        </p>
      )}
    </section>
  )
}

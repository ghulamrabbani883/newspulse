
import {
  adminNavigation,
  editorialNavigation,
  primaryNavigation,
  workspaceNavigation,
} from '../../data/dashboard'
import type { NavigationItem } from '../../types/navigation'
import { Avatar, Icon } from '../ui'

interface SidebarProps {
  activePage: string
  canManageContent: boolean
  displayName: string
  isAdmin: boolean
  isOpen: boolean
  unreadNotificationCount: number
  onNavigate: (page: string) => void
  onClose: () => void
  roleLabel: string
}

export function Sidebar({
  activePage,
  canManageContent,
  displayName,
  isAdmin,
  isOpen,
  unreadNotificationCount,
  onNavigate,
  onClose,
  roleLabel,
}: SidebarProps) {
  const renderNavigation = (items: readonly NavigationItem[]) =>
    items.map((item) => {
      const active = activePage === item.label

      return (
        <button
          key={item.label}
          type="button"
          onClick={() => onNavigate(item.label)}
          className={`flex w-full items-center gap-3 rounded-lg px-3 py-2.5 text-sm font-medium transition-colors ${
            active
              ? 'bg-emerald-50 text-emerald-700 dark:bg-emerald-950/60 dark:text-emerald-300'
              : 'text-gray-600 hover:bg-gray-100 dark:text-gray-400 dark:hover:bg-gray-800'
          }`}
        >
          <Icon name={item.icon} size={19} />
          <span className="flex-1 text-left">{item.label}</span>
          {item.label === 'Notifications' && unreadNotificationCount > 0 && (
            <span
              aria-label={`${unreadNotificationCount} unread notifications`}
              className="min-w-5 rounded-full bg-emerald-600 px-1.5 py-0.5 text-center text-[10px] font-bold text-white"
            >
              {unreadNotificationCount > 99 ? '99+' : unreadNotificationCount}
            </span>
          )}
        </button>
      )
    })

  return (
    <>
      {isOpen && (
        <button
          type="button"
          aria-label="Close navigation"
          onClick={onClose}
          className="fixed inset-0 z-40 bg-black/40 lg:hidden"
        />
      )}

      <aside
        className={`fixed inset-y-0 left-0 z-50 flex w-64 flex-col border-r border-gray-200 bg-white transition-transform duration-200 dark:border-gray-800 dark:bg-gray-950 lg:sticky lg:inset-y-auto lg:top-0 lg:bottom-auto lg:h-screen lg:self-start lg:translate-x-0 ${
          isOpen ? 'translate-x-0' : '-translate-x-full'
        }`}
      >
        <div className="flex h-20 items-center justify-between border-b border-gray-100 px-6 dark:border-gray-800">
          <button
            type="button"
            onClick={() => onNavigate('Overview')}
            className="flex items-center gap-2.5"
          >
            <span className="grid size-9 place-items-center rounded-xl bg-emerald-600 text-white">
              <Icon name="sparkles" size={20} />
            </span>

            <span className="text-lg font-extrabold tracking-tight text-gray-900 dark:text-white">
              NewsPulse
            </span>
          </button>

          <button
            type="button"
            onClick={onClose}
            aria-label="Close sidebar"
            className="rounded-lg p-2 text-gray-500 hover:bg-gray-100 lg:hidden dark:hover:bg-gray-800"
          >
            <Icon name="close" size={18} />
          </button>
        </div>

        <nav className="flex-1 space-y-7 overflow-y-auto px-4 py-6">
          <div className="space-y-2">
            <p className="px-3 text-[10px] font-bold tracking-widest text-gray-400">
              MENU
            </p>
            {renderNavigation(primaryNavigation)}
          </div>

          <div className="space-y-2">
            <p className="px-3 text-[10px] font-bold tracking-widest text-gray-400">
              WORKSPACE
            </p>
            {renderNavigation(workspaceNavigation)}
          </div>

          {canManageContent && (
            <div className="space-y-2">
              <p className="px-3 text-[10px] font-bold tracking-widest text-gray-400">
                EDITORIAL
              </p>
              {renderNavigation(editorialNavigation)}
            </div>
          )}

          {isAdmin && (
            <div className="space-y-2">
              <p className="px-3 text-[10px] font-bold tracking-widest text-gray-400">
                ADMIN
              </p>
              {renderNavigation(adminNavigation)}
            </div>
          )}

          <div className="space-y-2">
            <p className="px-3 text-[10px] font-bold tracking-widest text-gray-400">
              PREFERENCES
            </p>
            <button
              type="button"
              onClick={() => onNavigate('Settings')}
              className={`flex w-full items-center gap-3 rounded-lg px-3 py-2.5 text-sm font-medium ${
                activePage === 'Settings'
                  ? 'bg-emerald-50 text-emerald-700 dark:bg-emerald-950/60 dark:text-emerald-300'
                  : 'text-gray-600 hover:bg-gray-100 dark:text-gray-400 dark:hover:bg-gray-800'
              }`}
            >
              <Icon name="settings" size={19} />
              Settings
            </button>

            <button
              type="button"
              onClick={() => onNavigate('Help center')}
              className={`flex w-full items-center gap-3 rounded-lg px-3 py-2.5 text-sm font-medium ${
                activePage === 'Help center'
                  ? 'bg-emerald-50 text-emerald-700 dark:bg-emerald-950/60 dark:text-emerald-300'
                  : 'text-gray-600 hover:bg-gray-100 dark:text-gray-400 dark:hover:bg-gray-800'
              }`}
            >
              <Icon name="help" size={19} />
              Help center
            </button>
          </div>
        </nav>

        <div className="border-t border-gray-100 p-4 dark:border-gray-800">
          <button
            type="button"
            onClick={() => onNavigate('Settings')}
            className="flex w-full items-center gap-3 rounded-xl p-2 text-left hover:bg-gray-50 dark:hover:bg-gray-900"
          >
            <Avatar name={displayName} size="md" />
            <span className="min-w-0 flex-1">
              <span className="block truncate text-sm font-semibold text-gray-900 dark:text-white">
                {displayName}
              </span>
              <span className="block text-xs text-gray-500 dark:text-gray-400">
                {roleLabel}
              </span>
            </span>
            <Icon name="chevron" size={16} />
          </button>
        </div>
      </aside>
    </>
  )
}

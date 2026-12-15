
import {
  adminNavigation,
  primaryNavigation,
  workspaceNavigation,
} from '../../data/dashboard'
import { Avatar, Icon } from '../ui'

interface SidebarProps {
  activePage: string
  isAdmin: boolean
  isOpen: boolean
  onNavigate: (page: string) => void
  onClose: () => void
}

export function Sidebar({
  activePage,
  isAdmin,
  isOpen,
  onNavigate,
  onClose,
}: SidebarProps) {
  const renderNavigation = (
    items: readonly { label: string; icon: string }[],
  ) =>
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
          <Icon name={item.icon as Parameters<typeof Icon>[0]['name']} size={19} />
          <span>{item.label}</span>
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
        className={`fixed inset-y-0 left-0 z-50 flex w-64 flex-col border-r border-gray-200 bg-white transition-transform duration-200 dark:border-gray-800 dark:bg-gray-950 lg:static lg:translate-x-0 ${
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
            <Avatar name="Ghulam Rabbani" size="md" />
            <span className="min-w-0 flex-1">
              <span className="block truncate text-sm font-semibold text-gray-900 dark:text-white">
                Ghulam Rabbani
              </span>
              <span className="block text-xs text-gray-500 dark:text-gray-400">
                Personal workspace
              </span>
            </span>
            <Icon name="chevron" size={16} />
          </button>
        </div>
      </aside>
    </>
  )
}

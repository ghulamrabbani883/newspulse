
import { Avatar, Icon } from '../ui'

interface TopbarProps {
  activePage: string
  darkMode: boolean
  searchQuery: string
  onSearchChange: (value: string) => void
  onThemeToggle: () => void
  onMenuOpen: () => void
  onProfileClick: () => void
}

export function Topbar({
  activePage,
  darkMode,
  searchQuery,
  onSearchChange,
  onThemeToggle,
  onMenuOpen,
  onProfileClick,
}: TopbarProps) {
  return (
    <header className="sticky top-0 z-30 flex h-20 items-center justify-between gap-4 border-b border-gray-200 bg-white/90 px-4 backdrop-blur-xl sm:px-6 lg:px-8 dark:border-gray-800 dark:bg-gray-950/90">
      <div className="flex min-w-0 items-center gap-3">
        <button
          type="button"
          onClick={onMenuOpen}
          aria-label="Open navigation"
          className="rounded-lg p-2 text-gray-600 hover:bg-gray-100 lg:hidden dark:text-gray-300 dark:hover:bg-gray-800"
        >
          <Icon name="menu" size={20} />
        </button>

        <div className="min-w-0">
          <p className="truncate text-xs text-gray-400">Workspace /</p>
          <h1 className="truncate text-sm font-semibold text-gray-900 dark:text-white">
            {activePage}
          </h1>
        </div>
      </div>

      <div className="flex items-center gap-2 sm:gap-3">
        <label className="hidden h-10 w-64 items-center gap-2 rounded-lg border border-gray-200 bg-gray-50 px-3 focus-within:border-emerald-500 md:flex dark:border-gray-700 dark:bg-gray-900">
          <Icon name="search" size={17} className="text-gray-400" />
          <input
            type="search"
            value={searchQuery}
            onChange={(event) => onSearchChange(event.target.value)}
            placeholder="Search stories..."
            className="w-full bg-transparent text-sm text-gray-900 outline-none placeholder:text-gray-400 dark:text-white"
          />
          <kbd className="rounded border border-gray-200 px-1.5 py-0.5 text-[10px] text-gray-400 dark:border-gray-700">
            ⌘ K
          </kbd>
        </label>

        <button
          type="button"
          onClick={onThemeToggle}
          aria-label={darkMode ? 'Switch to light mode' : 'Switch to dark mode'}
          className="grid size-10 place-items-center rounded-lg text-gray-500 transition-colors hover:bg-gray-100 dark:text-gray-300 dark:hover:bg-gray-800"
        >
          <Icon name={darkMode ? 'sun' : 'moon'} size={19} />
        </button>

        <button
          type="button"
          onClick={onProfileClick}
          aria-label="Manage account sessions"
          className="rounded-full ring-2 ring-transparent transition hover:ring-emerald-500"
        >
          <Avatar name="Ghulam Rabbani" size="md" />
        </button>
      </div>
    </header>
  )
}

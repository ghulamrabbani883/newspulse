
import { useCallback, useEffect, useState } from 'react'
import {
  Navigate,
  Route,
  Routes,
  useLocation,
  useNavigate,
} from 'react-router-dom'
import { LoginPage } from './pages/LoginPage'
import { RegisterPage } from './pages/RegisterPage'
import { AccountSessionsPage } from './pages/AccountSessionsPage'
import { DiscoverPage } from './pages/DiscoverPage'
import { BookmarksPage } from './pages/BookmarksPage'
import { NotificationsPage } from './pages/NotificationsPage'
import { DigestSettingsPage } from './pages/DigestSettingsPage'
import { AdminUsersPage } from './pages/AdminUsersPage'
import { AIResearchPage } from './pages/AIResearchPage'
import { ArticlePage } from './pages/ArticlePage'
import { AdminArticlesPage } from './pages/AdminArticlesPage'
import { PersonalizedFeedPage } from './pages/PersonalizedFeedPage'
import { TopicsPage } from './pages/TopicsPage'
import { PublisherManagementPage } from './pages/PublisherManagementPage'
import { HelpCenterPage } from './pages/HelpCenterPage'
import { useAuth } from './context/auth'
import { useToast } from './context/ToastContext'
import { notificationsApi } from './lib/api'
import { Sidebar } from './components/layout/Sidebar'
import { Topbar } from './components/layout/Topbar'
import { WelcomeSection } from './components/dashboard/WelcomeSection'
import { BriefingBanner } from './components/dashboard/BriefingBanner'
import { StatsGrid } from './components/dashboard/StatsGrid'
import { StoriesSection } from './components/dashboard/StoriesSection'
import './App.css'

function SessionLoading() {
  return (
    <main
      role="status"
      className="grid min-h-screen place-items-center bg-white text-sm text-gray-500 dark:bg-gray-950 dark:text-gray-400"
    >
      Restoring your session...
    </main>
  )
}

function getActivePage(pathname: string) {
  if (pathname === '/feed') {
    return 'For you'
  }

  if (pathname === '/discover' || pathname.startsWith('/articles/')) {
    return 'Discover'
  }

  const pageByPath: Record<string, string> = {
    '/topics': 'Topics',
    '/bookmarks': 'Bookmarks',
    '/notifications': 'Notifications',
    '/settings': 'Settings',
    '/admin/users': 'User management',
    '/admin/articles': 'Article management',
    '/admin/publishers': 'Publisher management',
    '/ai-research': 'AI Research',
    '/help': 'Help center',
  }

  return pageByPath[pathname] ?? 'Overview'
}

function App() {
  const { user, isLoading } = useAuth()
  const showToast = useToast()
  const location = useLocation()
  const navigate = useNavigate()
  const displayName = user?.display_name?.trim() || user?.email || 'Account'
  const roleLabel =
    user?.role === 'admin'
      ? 'Administrator'
      : user?.role === 'editor'
        ? 'Editor'
        : 'Member'
  const canManageContent =
    user?.role === 'editor' || user?.role === 'admin'
  const activePage = getActivePage(location.pathname)
  const [darkMode, setDarkMode] = useState(false)
  const [sidebarOpen, setSidebarOpen] = useState(false)
  const [searchQuery, setSearchQuery] = useState('')
  const [unreadNotificationState, setUnreadNotificationState] = useState({
    userId: '',
    count: 0,
  })
  const userId = user?.id
  const unreadNotificationCount =
    userId && unreadNotificationState.userId === userId
      ? unreadNotificationState.count
      : 0
  const updateUnreadNotificationCount = useCallback(
    (count: number) => {
      if (userId) {
        setUnreadNotificationState({ userId, count })
      }
    },
    [userId],
  )

  useEffect(() => {
    if (!userId) {
      return
    }

    let isCurrentRequest = true
    notificationsApi
      .unreadCount()
      .then(({ unread_count }) => {
        if (isCurrentRequest) {
          updateUnreadNotificationCount(unread_count)
        }
      })
      .catch((cause: unknown) => {
        if (isCurrentRequest) {
          showToast(
            cause instanceof Error
              ? `Unable to load notification count: ${cause.message}`
              : 'Unable to load notification count.',
          )
        }
      })

    return () => {
      isCurrentRequest = false
    }
  }, [location.pathname, showToast, updateUnreadNotificationCount, userId])

  const navigateTo = (page: string) => {
    const routes: Record<string, string> = {
      Overview: '/',
      Discover: '/discover',
      Topics: '/topics',
      'For you': '/feed',
      Bookmarks: '/bookmarks',
      Notifications: '/notifications',
      Settings: '/settings',
      'User management': '/admin/users',
      'Article management': '/admin/articles',
      'Publisher management': '/admin/publishers',
      'AI Research': '/ai-research',
      'Help center': '/help',
    }
    const route = routes[page]

    if (!route) {
      return
    }

    navigate(route)
    setSidebarOpen(false)
  }

  const dashboard = (
    <div
      className={`min-h-screen bg-gray-50 font-sans text-gray-900 transition-colors dark:bg-gray-950 dark:text-gray-100 ${
        darkMode ? 'dark-theme' : ''
      }`}
    >
      <div className="flex min-h-screen">
        <Sidebar
          activePage={activePage}
          canManageContent={canManageContent}
          displayName={displayName}
          isAdmin={user?.role === 'admin'}
          isOpen={sidebarOpen}
          unreadNotificationCount={unreadNotificationCount}
          onNavigate={navigateTo}
          onClose={() => setSidebarOpen(false)}
          roleLabel={roleLabel}
        />

        <main className="flex min-w-0 flex-1 flex-col">
          <Topbar
            activePage={activePage}
            darkMode={darkMode}
            displayName={displayName}
            searchQuery={searchQuery}
            unreadNotificationCount={unreadNotificationCount}
            onSearchChange={setSearchQuery}
            onSearchSubmit={(query) => {
              const normalizedQuery = query.trim()
              if (!normalizedQuery) {
                return
              }
              navigate(`/discover?search=${encodeURIComponent(normalizedQuery)}`)
              setSidebarOpen(false)
            }}
            onNotificationsClick={() => navigateTo('Notifications')}
            onThemeToggle={() => setDarkMode((current) => !current)}
            onMenuOpen={() => setSidebarOpen(true)}
            onProfileClick={() => navigate('/account/sessions')}
          />

          <div className="w-full flex-1">
            <div className="mx-auto flex w-full max-w-[1600px] flex-col gap-8 px-4 py-7 sm:px-6 sm:py-8 lg:px-8 lg:py-10">
              <Routes>
                <Route
                  path="/"
                  element={
                    <>
                      <WelcomeSection
                        activePage={activePage}
                        onCustomize={() => navigateTo('Settings')}
                      />

                      <BriefingBanner
                        onExplore={() => navigateTo('AI Research')}
                      />

                      <StatsGrid />

                      <StoriesSection
                        onExploreAll={() => navigateTo('Discover')}
                      />

                      <footer className="flex flex-col gap-2 border-t border-gray-200 pt-5 text-xs text-gray-400 sm:flex-row sm:items-center sm:justify-between dark:border-gray-800">
                        <span>© 2026 NewsPulse</span>
                        <span>
                          Independent thinking starts with informed reading.
                        </span>
                      </footer>
                    </>
                  }
                />
                <Route
                  path="/discover"
                  element={<DiscoverPage key={location.search} />}
                />
                <Route path="/topics" element={<TopicsPage />} />
                <Route path="/feed" element={<PersonalizedFeedPage />} />
                <Route path="/bookmarks" element={<BookmarksPage />} />
                <Route
                  path="/notifications"
                  element={
                    <NotificationsPage
                      onUnreadCountChange={updateUnreadNotificationCount}
                    />
                  }
                />
                <Route path="/settings" element={<DigestSettingsPage />} />
                <Route path="/ai-research" element={<AIResearchPage />} />
                <Route path="/help" element={<HelpCenterPage />} />
                <Route
                  path="/admin/articles"
                  element={
                    canManageContent ? (
                      <AdminArticlesPage />
                    ) : (
                      <Navigate to="/" replace />
                    )
                  }
                />
                <Route
                  path="/admin/publishers"
                  element={
                    canManageContent ? (
                      <PublisherManagementPage />
                    ) : (
                      <Navigate to="/" replace />
                    )
                  }
                />
                <Route
                  path="/admin/users"
                  element={
                    user?.role === 'admin' ? (
                      <AdminUsersPage />
                    ) : (
                      <Navigate to="/" replace />
                    )
                  }
                />
                <Route path="/articles/:slug" element={<ArticlePage />} />
                <Route path="*" element={<Navigate to="/" replace />} />
              </Routes>
            </div>
          </div>
        </main>
      </div>
    </div>
  )

  const protectedDashboard = isLoading ? (
    <SessionLoading />
  ) : user ? (
    dashboard
  ) : (
    <Navigate to="/login" replace />
  )

  return (
    <Routes>
      <Route
        path="/login"
        element={
          isLoading ? (
            <SessionLoading />
          ) : user ? (
            <Navigate
              to={user.role === 'admin' ? '/admin/articles' : '/'}
              replace
            />
          ) : (
            <LoginPage onRegister={() => navigate('/register')} />
          )
        }
      />
      <Route
        path="/register"
        element={
          isLoading ? (
            <SessionLoading />
          ) : user ? (
            <Navigate
              to={user.role === 'admin' ? '/admin/articles' : '/'}
              replace
            />
          ) : (
            <RegisterPage onLogin={() => navigate('/login')} />
          )
        }
      />
      <Route path="/*" element={protectedDashboard} />
      <Route
        path="/account/sessions"
        element={
          isLoading ? (
            <SessionLoading />
          ) : user ? (
            <AccountSessionsPage darkMode={darkMode} />
          ) : (
            <Navigate to="/login" replace />
          )
        }
      />
    </Routes>
  )
}

export default App

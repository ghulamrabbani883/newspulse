
import { useState } from 'react'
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
import { PersonalizedFeedPage } from './pages/PersonalizedFeedPage'
import { useAuth } from './context/auth'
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

function App() {
  const { user, isLoading } = useAuth()
  const location = useLocation()
  const navigate = useNavigate()
  const [selectedPage, setSelectedPage] = useState('Overview')
  const activePage =
    location.pathname === '/feed'
      ? 'For you'
      : location.pathname === '/discover' ||
          location.pathname.startsWith('/articles/')
        ? 'Discover'
        : location.pathname === '/bookmarks'
          ? 'Bookmarks'
          : location.pathname === '/notifications'
            ? 'Notifications'
            : location.pathname === '/settings'
              ? 'Settings'
              : location.pathname === '/admin/users'
                ? 'Administration'
                : location.pathname === '/ai-research'
                  ? 'AI Research'
              : selectedPage
  const [darkMode, setDarkMode] = useState(false)
  const [sidebarOpen, setSidebarOpen] = useState(false)
  const [searchQuery, setSearchQuery] = useState('')

  const navigateTo = (page: string) => {
    const route =
      page === 'Discover'
        ? '/discover'
        : page === 'For you'
          ? '/feed'
          : page === 'Bookmarks'
            ? '/bookmarks'
            : page === 'Notifications'
              ? '/notifications'
              : page === 'Settings'
                ? '/settings'
                : page === 'Administration'
                  ? '/admin/users'
                  : page === 'AI Research'
                    ? '/ai-research'
                : '/'
    setSelectedPage(route === '/' ? page : 'Overview')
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
          isAdmin={user?.role === 'admin'}
          isOpen={sidebarOpen}
          onNavigate={navigateTo}
          onClose={() => setSidebarOpen(false)}
        />

        <main className="flex min-w-0 flex-1 flex-col">
          <Topbar
            activePage={activePage}
            darkMode={darkMode}
            searchQuery={searchQuery}
            onSearchChange={setSearchQuery}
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
                <Route path="/discover" element={<DiscoverPage />} />
                <Route path="/feed" element={<PersonalizedFeedPage />} />
                <Route path="/bookmarks" element={<BookmarksPage />} />
                <Route path="/notifications" element={<NotificationsPage />} />
                <Route path="/settings" element={<DigestSettingsPage />} />
                <Route path="/ai-research" element={<AIResearchPage />} />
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
            <Navigate to="/" replace />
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
            <Navigate to="/" replace />
          ) : (
            <RegisterPage onLogin={() => navigate('/login')} />
          )
        }
      />
      <Route path="/" element={protectedDashboard} />
      <Route path="/discover" element={protectedDashboard} />
      <Route path="/feed" element={protectedDashboard} />
      <Route path="/bookmarks" element={protectedDashboard} />
      <Route path="/notifications" element={protectedDashboard} />
      <Route path="/settings" element={protectedDashboard} />
      <Route path="/admin/users" element={protectedDashboard} />
      <Route path="/ai-research" element={protectedDashboard} />
      <Route path="/articles/:slug" element={protectedDashboard} />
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
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  )
}

export default App

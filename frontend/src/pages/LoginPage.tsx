
import { useLocation } from 'react-router-dom'
import { AuthLayout } from '../components/auth/AuthLayout'
import { LoginForm } from '../components/auth/LoginForm'

interface LoginPageProps {
  onRegister: () => void
}

export function LoginPage({ onRegister }: LoginPageProps) {
  const location = useLocation()
  const state = location.state
  const passwordChanged =
    typeof state === 'object' &&
    state !== null &&
    'passwordChanged' in state &&
    state.passwordChanged === true
  const logoutWarning =
    passwordChanged &&
    typeof state === 'object' &&
    state !== null &&
    'logoutWarning' in state &&
    state.logoutWarning === true

  return (
    <AuthLayout
      title="Welcome back"
      subtitle="Sign in to continue exploring the stories that matter."
      footer={
        <span>
          By continuing, you agree to use NewsPulse responsibly and respect
          the perspectives of others.
        </span>
      }
    >
      <div className="space-y-4">
        {passwordChanged && (
          <div
            role="status"
            className="rounded-lg border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-800 dark:border-emerald-900 dark:bg-emerald-950/40 dark:text-emerald-300"
          >
            <p>Password changed. Sign in again with your new password.</p>
            {logoutWarning && (
              <p className="mt-1">
                Your local session was cleared, but the sign-out request could
                not be confirmed.
              </p>
            )}
          </div>
        )}
        <LoginForm onRegister={onRegister} />
      </div>
    </AuthLayout>
  )
}

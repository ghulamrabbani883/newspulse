
import { AuthLayout } from '../components/auth/AuthLayout'
import { RegisterForm } from '../components/auth/RegisterForm'

interface RegisterPageProps {
  onLogin: () => void
}

export function RegisterPage({ onLogin }: RegisterPageProps) {
  return (
    <AuthLayout
      title="Create your account"
      subtitle="Join NewsPulse and build a more informed perspective."
      footer={
        <span>
          Your account starts with the member role. You can explore NewsPulse
          as soon as you sign in.
        </span>
      }
    >
      <RegisterForm onLogin={onLogin} />
    </AuthLayout>
  )
}

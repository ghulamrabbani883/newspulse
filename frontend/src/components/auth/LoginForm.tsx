
import { useState, type FormEvent } from 'react'
import { useToast } from '../../context/ToastContext'
import { ApiError } from '../../lib/api'
import { useAuth } from '../../context/auth'
import { Button, Input } from '../ui'

interface LoginFormProps {
  onRegister: () => void
}

export function LoginForm({ onRegister }: LoginFormProps) {
  const { login } = useAuth()
  const showToast = useToast()

  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [isSubmitting, setIsSubmitting] = useState(false)

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setIsSubmitting(true)

    try {
      await login({ email: email.trim().toLowerCase(), password })
    } catch (err) {
      showToast(
        err instanceof ApiError
          ? err.message
          : 'Unable to sign in. Please try again.',
      )
    } finally {
      setIsSubmitting(false)
    }
  }

  return (
    <form onSubmit={handleSubmit} className="space-y-5">
      <Input
        label="Email address"
        name="email"
        type="email"
        autoComplete="email"
        placeholder="you@example.com"
        value={email}
        onChange={(event) => setEmail(event.target.value)}
        required
      />

      <Input
        label="Password"
        name="password"
        type="password"
        autoComplete="current-password"
        placeholder="Enter your password"
        value={password}
        onChange={(event) => setPassword(event.target.value)}
        required
      />

      <Button
        type="submit"
        loading={isSubmitting}
        disabled={!email.trim() || !password}
        className="w-full"
      >
        Sign in
      </Button>

      <p className="text-center text-sm text-gray-500 dark:text-gray-400">
        New to NewsPulse?{' '}
        <button
          type="button"
          onClick={onRegister}
          className="font-semibold text-emerald-600 hover:text-emerald-700 dark:text-emerald-400"
        >
          Create an account
        </button>
      </p>
    </form>
  )
}

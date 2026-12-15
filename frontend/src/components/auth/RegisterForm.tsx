
import { useState, type FormEvent } from 'react'
import { useToast } from '../../context/ToastContext'
import { ApiError } from '../../lib/api'
import { useAuth } from '../../context/auth'
import { Button, Input } from '../ui'

interface RegisterFormProps {
  onLogin: () => void
}

export function RegisterForm({ onLogin }: RegisterFormProps) {
  const { register } = useAuth()
  const showToast = useToast()

  const [displayName, setDisplayName] = useState('')
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [confirmPassword, setConfirmPassword] = useState('')
  const [success, setSuccess] = useState(false)
  const [isSubmitting, setIsSubmitting] = useState(false)

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()

    if (password.length < 8 || password.length > 128) {
      showToast('Password must contain between 8 and 128 characters.')
      return
    }

    if (password !== confirmPassword) {
      showToast('Your passwords do not match.')
      return
    }

    setIsSubmitting(true)

    try {
      await register({
        display_name: displayName.trim() || undefined,
        email: email.trim().toLowerCase(),
        password,
      })

      setSuccess(true)
    } catch (err) {
      showToast(
        err instanceof ApiError
          ? err.message
          : 'Unable to create your account. Please try again.',
      )
    } finally {
      setIsSubmitting(false)
    }
  }

  if (success) {
    return (
      <div className="space-y-4 rounded-xl border border-emerald-200 bg-emerald-50 p-5 dark:border-emerald-900 dark:bg-emerald-950/40">
        <h2 className="font-semibold text-emerald-800 dark:text-emerald-300">
          Account created successfully!
        </h2>

        <p className="text-sm leading-relaxed text-emerald-700 dark:text-emerald-400">
          Your NewsPulse account is ready. Sign in to continue.
        </p>

        <Button onClick={onLogin} className="w-full">
          Go to sign in
        </Button>
      </div>
    )
  }
  return (
    <form onSubmit={handleSubmit} className="space-y-4">
      <Input
        label="Full name"
        name="display_name"
        autoComplete="name"
        placeholder="Your name"
        value={displayName}
        onChange={(event) => setDisplayName(event.target.value)}
      />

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
        autoComplete="new-password"
        placeholder="At least 8 characters"
        value={password}
        onChange={(event) => setPassword(event.target.value)}
        minLength={8}
        maxLength={128}
        required
      />

      <Input
        label="Confirm password"
        name="confirm_password"
        type="password"
        autoComplete="new-password"
        placeholder="Re-enter your password"
        value={confirmPassword}
        onChange={(event) => setConfirmPassword(event.target.value)}
        minLength={8}
        maxLength={128}
        required
      />

      <p className="text-xs leading-relaxed text-gray-500 dark:text-gray-400">
        Your password must be between 8 and 128 characters.
      </p>

      <Button
        type="submit"
        loading={isSubmitting}
        disabled={
          !email.trim() ||
          !password ||
          !confirmPassword
        }
        className="w-full"
      >
        Create account
      </Button>

      <p className="text-center text-sm text-gray-500 dark:text-gray-400">
        Already have an account?{' '}
        <button
          type="button"
          onClick={onLogin}
          className="font-semibold text-emerald-600 hover:text-emerald-700 dark:text-emerald-400"
        >
          Sign in
        </button>
      </p>
    </form>
  )
}


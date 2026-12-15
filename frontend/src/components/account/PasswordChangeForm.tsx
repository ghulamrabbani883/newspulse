import { useState, type FormEvent } from 'react'
import { useNavigate } from 'react-router-dom'
import { useToast } from '../../context/ToastContext'
import { useAuth } from '../../context/auth'
import { accountApi, ApiError } from '../../lib/api'
import { Button, Card, Input } from '../ui'

export function PasswordChangeForm() {
  const { logout } = useAuth()
  const navigate = useNavigate()
  const showToast = useToast()
  const [currentPassword, setCurrentPassword] = useState('')
  const [newPassword, setNewPassword] = useState('')
  const [confirmPassword, setConfirmPassword] = useState('')
  const [isSubmitting, setIsSubmitting] = useState(false)

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()

    if (newPassword.length < 8 || newPassword.length > 128) {
      showToast('Your new password must be between 8 and 128 characters.')
      return
    }

    if (newPassword !== confirmPassword) {
      showToast('Your new passwords do not match.')
      return
    }

    if (newPassword === currentPassword) {
      showToast('Your new password must differ from your current password.')
      return
    }

    setIsSubmitting(true)

    try {
      await accountApi.changePassword({
        current_password: currentPassword,
        new_password: newPassword,
      })

      let logoutWarning = false

      try {
        await logout()
      } catch {
        logoutWarning = true
      }

      navigate('/login', {
        replace: true,
        state: { passwordChanged: true, logoutWarning },
      })
    } catch (cause) {
      showToast(
        cause instanceof ApiError
          ? cause.message
          : 'Unable to change your password. Please try again.',
      )
    } finally {
      setIsSubmitting(false)
    }
  }

  return (
    <Card>
      <form onSubmit={handleSubmit} className="space-y-4">
        <Input
          label="Current password"
          name="current_password"
          type="password"
          autoComplete="current-password"
          value={currentPassword}
          onChange={(event) => setCurrentPassword(event.target.value)}
          maxLength={128}
          required
        />

        <Input
          label="New password"
          name="new_password"
          type="password"
          autoComplete="new-password"
          hint="Use between 8 and 128 characters."
          value={newPassword}
          onChange={(event) => setNewPassword(event.target.value)}
          minLength={8}
          maxLength={128}
          required
        />

        <Input
          label="Confirm new password"
          name="confirm_password"
          type="password"
          autoComplete="new-password"
          value={confirmPassword}
          onChange={(event) => setConfirmPassword(event.target.value)}
          minLength={8}
          maxLength={128}
          required
        />

        <div className="space-y-3">
          <p className="text-xs leading-relaxed text-gray-500 dark:text-gray-400">
            Changing your password signs out all devices. You will need to sign
            in again with your new password.
          </p>
          <Button
            type="submit"
            loading={isSubmitting}
            disabled={
              !currentPassword ||
              !newPassword ||
              !confirmPassword ||
              isSubmitting
            }
          >
            Update password
          </Button>
        </div>
      </form>
    </Card>
  )
}

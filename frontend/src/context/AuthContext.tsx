
import {
  useCallback,
  useEffect,
  useState,
  type ReactNode,
} from 'react'
import { authApi, refreshAccessToken, setAccessToken } from '../lib/api'
import { AuthContext } from './auth'
import type {
  LoginPayload,
  RegisterPayload,
  User,
} from '../types/auth'

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null)
  const [isLoading, setIsLoading] = useState(true)

  useEffect(() => {
    let active = true

    async function restoreSession() {
      try {
        const token = await refreshAccessToken()

        if (!token) return

        const currentUser = await authApi.me()

        if (active) {
          setUser(currentUser)
        }
      } catch {
        setAccessToken(null)

        if (active) {
          setUser(null)
        }
      } finally {
        if (active) {
          setIsLoading(false)
        }
      }
    }

    void restoreSession()

    return () => {
      active = false
    }
  }, [])

  const login = useCallback(async (payload: LoginPayload) => {
    await authApi.login(payload)

    try {
      const currentUser = await authApi.me()
      setUser(currentUser)
    } catch (error) {
      setAccessToken(null)
      throw error
    }
  }, [])

  const register = useCallback(async (payload: RegisterPayload) => {
    await authApi.register(payload)
  }, [])

  const logout = useCallback(async () => {
    try {
      await authApi.logout()
    } finally {
      setUser(null)
    }
  }, [])

  const value = {
    user,
    isAuthenticated: Boolean(user),
    isLoading,
    login,
    register,
    logout,
  }

  return (
    <AuthContext.Provider value={value}>
      {children}
    </AuthContext.Provider>
  )
}

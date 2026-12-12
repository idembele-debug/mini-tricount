import { useEffect, useState } from 'react'
import { clearSession, errorMessage, hasSessionToken, loginUser, registerUser, restoreSession, setUnauthorizedHandler } from '../services/api.ts'
import type { User } from '../types/index.ts'

export function useSession() {
  const [user, setUser] = useState<User | null>(null)
  const [pending, setPending] = useState(true)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    setUnauthorizedHandler(() => {
      clearSession()
      setUser(null)
    })
    if (hasSessionToken()) {
      void restoreSession().then(setUser).catch(() => clearSession()).finally(() => setPending(false))
    } else {
      setPending(false)
    }
    return () => setUnauthorizedHandler(null)
  }, [])

  async function login(email: string, password: string) {
    setPending(true)
    setError(null)
    try {
      setUser(await loginUser(email, password))
    } catch (caught) {
      setError(errorMessage(caught, 'Connexion impossible.'))
    } finally {
      setPending(false)
    }
  }

  async function register(email: string, password: string, name: string) {
    setPending(true)
    setError(null)
    try {
      setUser(await registerUser(email, password, name))
    } catch (caught) {
      setError(errorMessage(caught, 'Inscription impossible.'))
    } finally {
      setPending(false)
    }
  }

  function logout() {
    clearSession()
    setUser(null)
    setError(null)
  }

  function clearError() {
    setError(null)
  }

  function updateUser(next: User) { setUser(next) }

  return { user, pending, error, login, register, logout, clearError, updateUser }
}

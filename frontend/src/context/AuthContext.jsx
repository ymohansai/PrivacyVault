import { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react'
import { authService } from '../services/auth'

const AuthContext = createContext(null)

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null)
  const [expiresAt, setExpiresAt] = useState(null)
  const [loading, setLoading] = useState(true)

  const refresh = useCallback(async () => {
    try {
      const data = await authService.me()
      setUser(data.user)
      setExpiresAt(data.session_expires_at)
    } catch {
      setUser(null)
      setExpiresAt(null)
    }
  }, [])

  useEffect(() => {
    document.documentElement.classList.toggle('dark', user?.theme === 'DARK')
  }, [user?.theme])

  useEffect(() => { refresh().finally(() => setLoading(false)) }, [refresh])

  useEffect(() => {
    const onUnauthorized = () => { setUser(null); setExpiresAt(null) }
    window.addEventListener('tv:unauthorized', onUnauthorized)
    return () => window.removeEventListener('tv:unauthorized', onUnauthorized)
  }, [])

  const login = useCallback(async (email, password) => {
    await authService.login(email, password)
    await refresh()
  }, [refresh])

  const logout = useCallback(async () => {
    try { await authService.logout() } finally { setUser(null); setExpiresAt(null) }
  }, [])

  const value = useMemo(() => ({ user, expiresAt, loading, login, logout, refresh, register: authService.register }),
    [user, expiresAt, loading, login, logout, refresh])
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}

export function useAuth() {
  const ctx = useContext(AuthContext)
  if (!ctx) throw new Error('useAuth must be used inside <AuthProvider>')
  return ctx
}

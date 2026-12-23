import { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react'
import { clearToken, getToken, request, setToken as persistToken } from '../api/client'

const USER_KEY = 'ds_user'
const AuthContext = createContext(null)

function readUser() {
  try {
    const raw = localStorage.getItem(USER_KEY)
    return raw ? JSON.parse(raw) : null
  } catch {
    return null
  }
}

function writeUser(user) {
  if (user) localStorage.setItem(USER_KEY, JSON.stringify(user))
  else localStorage.removeItem(USER_KEY)
}

export function AuthProvider({ children }) {
  const [token, setToken] = useState(() => getToken())
  const [user, setUser] = useState(readUser)
  const [loading, setLoading] = useState(() => Boolean(getToken()))

  const applySession = useCallback((data) => {
    persistToken(data.access_token)
    writeUser(data.user)
    setToken(data.access_token)
    setUser(data.user)
  }, [])

  const logout = useCallback(() => {
    clearToken()
    writeUser(null)
    setToken('')
    setUser(null)
  }, [])

  useEffect(() => {
    if (!token) {
      setLoading(false)
      return undefined
    }
    let cancelled = false
    setLoading(true)
    request('/auth/me')
      .then((data) => {
        if (cancelled) return
        writeUser(data)
        setUser(data)
      })
      .catch(() => {
        if (!cancelled) logout()
      })
      .finally(() => {
        if (!cancelled) setLoading(false)
      })
    return () => {
      cancelled = true
    }
  }, [token, logout])

  useEffect(() => {
    window.addEventListener('ds:unauthorized', logout)
    return () => window.removeEventListener('ds:unauthorized', logout)
  }, [logout])

  const login = useCallback(
    async (username, password) => {
      const data = await request('/auth/login', {
        method: 'POST',
        body: { username, password },
        auth: false,
      })
      applySession(data)
      return data
    },
    [applySession],
  )

  const register = useCallback(
    async (username, password) => {
      const data = await request('/auth/register', {
        method: 'POST',
        body: { username, password },
        auth: false,
      })
      applySession(data)
      return data
    },
    [applySession],
  )

  const value = useMemo(
    () => ({ token, user, loading, login, register, logout }),
    [token, user, loading, login, register, logout],
  )

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}

export function useAuth() {
  const context = useContext(AuthContext)
  if (!context) throw new Error('useAuth 必须在 AuthProvider 内使用')
  return context
}

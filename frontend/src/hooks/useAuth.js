import { useEffect, useState } from 'react'
import { fetchMe, login, register } from '../api/client'

const TOKEN_KEY = 'oral-agent-token'

export function useAuth() {
  const [token, setToken] = useState(localStorage.getItem(TOKEN_KEY) || '')
  const [user, setUser] = useState(null)
  const [loading, setLoading] = useState(Boolean(token))
  const [error, setError] = useState('')

  useEffect(() => {
    if (!token) {
      setUser(null)
      setLoading(false)
      return
    }
    setLoading(true)
    fetchMe(token)
      .then((payload) => {
        setUser(payload.user)
        setError('')
      })
      .catch(() => {
        localStorage.removeItem(TOKEN_KEY)
        setToken('')
        setUser(null)
      })
      .finally(() => setLoading(false))
  }, [token])

  const signIn = async (username, password, mode) => {
    setError('')
    const action = mode === 'register' ? register : login
    const payload = await action(username, password)
    localStorage.setItem(TOKEN_KEY, payload.token)
    setToken(payload.token)
    setUser(payload.user)
  }

  const logout = () => {
    localStorage.removeItem(TOKEN_KEY)
    setToken('')
    setUser(null)
    setError('')
  }

  return {
    token,
    user,
    loading,
    error,
    setError,
    signIn,
    logout,
    authenticated: Boolean(token && user),
  }
}

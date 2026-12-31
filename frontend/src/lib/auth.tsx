import React, { useEffect, useState } from 'react'
import { apiRequest, clearTokens, getAccessToken, getRefreshToken, setTokens } from './api'
import { AuthContext } from './auth-context'
import type { AuthResponse, UserProfile } from '../types'

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<UserProfile | null>(null)
  const [loading, setLoading] = useState<boolean>(() => Boolean(getAccessToken()))

  useEffect(() => {
    const token = getAccessToken()
    if (!token) return

    let cancelled = false
    apiRequest<UserProfile>('/auth/me')
      .then((profile) => {
        if (!cancelled) setUser(profile)
      })
      .catch(() => {
        if (!cancelled) {
          clearTokens()
          setUser(null)
        }
      })
      .finally(() => {
        if (!cancelled) setLoading(false)
      })
    return () => {
      cancelled = true
    }
  }, [])

  const login = async (email: string, password: string) => {
    const data = await apiRequest<AuthResponse>('/auth/login', {
      method: 'POST',
      body: JSON.stringify({ email, password }),
    })
    setTokens(data.access_token, data.refresh_token)
    setUser(data.user)
  }

  const register = async (payload: {
    email: string
    full_name: string
    password: string
    tenant_name?: string
    role?: string
  }) => {
    const data = await apiRequest<AuthResponse>('/auth/register', {
      method: 'POST',
      body: JSON.stringify(payload),
    })
    setTokens(data.access_token, data.refresh_token)
    setUser(data.user)
  }

  const logout = async () => {
    const refresh = getRefreshToken()
    if (refresh) {
      try {
        await apiRequest('/auth/logout', {
          method: 'POST',
          body: JSON.stringify({ refresh_token: refresh }),
        })
      } catch {
        // ignore network error on logout
      }
    }
    clearTokens()
    setUser(null)
  }

  const hasPermission = (perm: string) => !!user?.permissions.includes(perm)

  return (
    <AuthContext.Provider value={{ user, loading, login, register, logout, hasPermission }}>
      {children}
    </AuthContext.Provider>
  )
}

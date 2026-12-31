import { createContext, useContext } from 'react'
import type { UserProfile } from '../types'

export interface AuthContextValue {
  user: UserProfile | null
  loading: boolean
  login: (email: string, password: string) => Promise<void>
  register: (payload: {
    email: string
    full_name: string
    password: string
    tenant_name?: string
    role?: string
  }) => Promise<void>
  logout: () => Promise<void>
  hasPermission: (perm: string) => boolean
}

export const AuthContext = createContext<AuthContextValue | null>(null)

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext)
  if (!ctx) throw new Error('useAuth must be used inside AuthProvider')
  return ctx
}

/**
 * Zustand auth store.
 *
 * Stores:
 *   accessToken   — short-lived JWT kept in memory only (never persisted to localStorage)
 *   refreshToken  — long-lived JWT persisted to localStorage for silent refresh across reloads
 *   user          — basic profile (id, name, email, role) persisted to localStorage
 *
 * api.ts reads tokens directly from the store to avoid circular imports.
 */

import { create } from 'zustand'
import { persist } from 'zustand/middleware'

export interface AuthUser {
  user_id: string
  name: string
  email: string
  role: 'organizer' | 'member'
  is_active: boolean
}

interface AuthState {
  accessToken: string | null
  refreshToken: string | null
  user: AuthUser | null

  // Actions
  setAuth: (accessToken: string, refreshToken: string, user: AuthUser) => void
  setTokens: (accessToken: string, refreshToken: string) => void
  setUser: (user: AuthUser) => void
  logout: () => void
  isAuthenticated: () => boolean
  isOrganizer: () => boolean
}

export const useAuthStore = create<AuthState>()(
  persist(
    (set, get) => ({
      accessToken: null,
      refreshToken: null,
      user: null,

      setAuth: (accessToken, refreshToken, user) =>
        set({ accessToken, refreshToken, user }),

      setTokens: (accessToken, refreshToken) =>
        set({ accessToken, refreshToken }),

      setUser: (user) => set({ user }),

      logout: () => {
        // Fire-and-forget: revoke the refresh token server-side.
        // Import lazily to avoid circular dependency.
        const refreshToken = get().refreshToken
        if (refreshToken) {
          import('@/lib/api').then(({ authApi }) => {
            authApi.logout(refreshToken).catch(() => {
              // Ignore — local state is cleared regardless
            })
          })
        }
        set({ accessToken: null, refreshToken: null, user: null })
      },

      isAuthenticated: () => Boolean((get().accessToken || get().refreshToken) && get().user),

      isOrganizer: () => get().user?.role === 'organizer',
    }),
    {
      name: 'auth-storage',
      // accessToken is kept in memory only — never written to localStorage
      // (reduces XSS blast radius; a page reload triggers a silent refresh)
      partialize: (state) => ({
        refreshToken: state.refreshToken,
        user: state.user,
      }),
    }
  )
)

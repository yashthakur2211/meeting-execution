/**
 * useAuth — convenience hook wrapping the auth store + login/register mutations.
 */

import { useMutation, useQuery } from '@tanstack/react-query'
import { useNavigate } from 'react-router-dom'
import { authApi } from '@/lib/api'
import { queryClient } from '@/lib/queryClient'
import { useAuthStore, type AuthUser } from '@/store/authStore'

interface LoginData {
  email: string
  password: string
}

interface RegisterData {
  name: string
  email: string
  password: string
}

export function useAuth() {
  const { user, accessToken, setAuth, setUser, logout, isAuthenticated, isOrganizer } =
    useAuthStore()
  const navigate = useNavigate()

  // ── Login mutation ─────────────────────────────────────────────────────────
  const loginMutation = useMutation({
    mutationFn: (data: LoginData) => authApi.login(data),
    onSuccess: (response) => {
      const { access_token, refresh_token, user: userData } = response.data
      setAuth(access_token, refresh_token, userData as AuthUser)
      navigate('/dashboard')
    },
  })

  // ── Register mutation ──────────────────────────────────────────────────────
  const registerMutation = useMutation({
    mutationFn: (data: RegisterData) => authApi.register(data),
    onSuccess: (response) => {
      const { access_token, refresh_token, user: userData } = response.data
      setAuth(access_token, refresh_token, userData as AuthUser)
      navigate('/dashboard')
    },
  })

  // ── Me query (refresh profile on mount) ───────────────────────────────────
  useQuery({
    queryKey: ['auth', 'me'],
    queryFn: async () => {
      const response = await authApi.me()
      setUser(response.data as AuthUser)
      return response.data
    },
    enabled: Boolean(accessToken) && !user,
    staleTime: Infinity,
  })

  // ── Logout ─────────────────────────────────────────────────────────────────
  const handleLogout = () => {
    logout()
    queryClient.clear()
    navigate('/login')
  }

  return {
    user,
    isAuthenticated: isAuthenticated(),
    isOrganizer: isOrganizer(),
    login: loginMutation.mutate,
    loginError: loginMutation.error,
    isLoggingIn: loginMutation.isPending,
    register: registerMutation.mutate,
    registerError: registerMutation.error,
    isRegistering: registerMutation.isPending,
    logout: handleLogout,
  }
}

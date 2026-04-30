/**
 * Axios instance with:
 *  - Base URL pointing at the FastAPI backend
 *  - Automatic JWT Bearer header injection from Zustand auth store
 *  - 401 → silent token refresh → one automatic retry
 *  - On refresh failure → logout and redirect to /login
 */

import axios, { AxiosError, type InternalAxiosRequestConfig } from 'axios'
import { useAuthStore } from '@/store/authStore'

// Base URL — in dev Vite proxies /api → http://localhost:8000
const BASE_URL = '/api'

export const api = axios.create({
  baseURL: BASE_URL,
  headers: { 'Content-Type': 'application/json' },
  withCredentials: false,
})

// Track in-flight refresh to prevent parallel refresh storms
let isRefreshing = false
let refreshSubscribers: ((token: string) => void)[] = []

function onRefreshed(token: string) {
  refreshSubscribers.forEach((cb) => cb(token))
  refreshSubscribers = []
}

function addRefreshSubscriber(cb: (token: string) => void) {
  refreshSubscribers.push(cb)
}

// ── Request interceptor: inject access token ──────────────────────────────────

api.interceptors.request.use((config: InternalAxiosRequestConfig) => {
  // Import here to avoid circular dependency with the store file
  const token = getAccessToken()
  if (token && config.headers) {
    config.headers['Authorization'] = `Bearer ${token}`
  }
  return config
})

// ── Response interceptor: handle 401 with refresh ────────────────────────────

api.interceptors.response.use(
  (response) => response,
  async (error: AxiosError) => {
    const originalRequest = error.config as InternalAxiosRequestConfig & {
      _retry?: boolean
    }

    if (error.response?.status !== 401 || originalRequest._retry) {
      return Promise.reject(error)
    }

    const refreshToken = getRefreshToken()
    if (!refreshToken) {
      logout()
      return Promise.reject(error)
    }

    if (isRefreshing) {
      // Queue this request until the refresh completes
      return new Promise((resolve) => {
        addRefreshSubscriber((token) => {
          if (originalRequest.headers) {
            originalRequest.headers['Authorization'] = `Bearer ${token}`
          }
          resolve(api(originalRequest))
        })
      })
    }

    originalRequest._retry = true
    isRefreshing = true

    try {
      const { data } = await axios.post(`${BASE_URL}/auth/refresh`, {
        refresh_token: refreshToken,
      })
      const newAccessToken: string = data.access_token
      const newRefreshToken: string = data.refresh_token

      setTokens(newAccessToken, newRefreshToken)
      onRefreshed(newAccessToken)

      if (originalRequest.headers) {
        originalRequest.headers['Authorization'] = `Bearer ${newAccessToken}`
      }
      return api(originalRequest)
    } catch {
      logout()
      return Promise.reject(error)
    } finally {
      isRefreshing = false
    }
  }
)

// ── Token helpers (read directly from Zustand store in-memory state) ─────────

function getAccessToken(): string | null {
  return useAuthStore.getState().accessToken
}

function getRefreshToken(): string | null {
  return useAuthStore.getState().refreshToken
}

function setTokens(access: string, refresh: string) {
  useAuthStore.getState().setTokens(access, refresh)
}

function logout() {
  useAuthStore.getState().logout()
  window.location.href = '/login'
}

// ── Typed API helpers ─────────────────────────────────────────────────────────

export const authApi = {
  register: (data: { name: string; email: string; password: string }) =>
    api.post('/auth/register', data),

  login: (data: { email: string; password: string }) =>
    api.post('/auth/login', data),

  refresh: (refreshToken: string) =>
    api.post('/auth/refresh', { refresh_token: refreshToken }),

  /** Revoke the refresh token server-side, then clear local state. */
  logout: (refreshToken: string) =>
    api.post('/auth/logout', { refresh_token: refreshToken }),

  verifyEmail: (token: string) =>
    api.get('/auth/verify-email', { params: { token } }),

  resendVerification: (email: string) =>
    api.post('/auth/resend-verification', { email }),

  me: () => api.get('/auth/me'),

  /** Exchange a Firebase ID token for an app JWT */
  socialLogin: (data: { firebase_token: string; provider: string }) =>
    api.post('/auth/social', data),
}

export const meetingsApi = {
  list: (page = 1, pageSize = 20) =>
    api.get('/meetings', { params: { page, page_size: pageSize } }),

  get: (id: string) => api.get(`/meetings/${id}`),

  create: (data: { title: string }) => api.post('/meetings', data),

  getStatus: (id: string) => api.get(`/meetings/${id}/status`),

  upload: (id: string, formData: FormData, signal?: AbortSignal) =>
    api.post(`/meetings/${id}/upload`, formData, {
      headers: { 'Content-Type': 'multipart/form-data' },
      signal,
    }),

  uploadTranscript: (id: string, formData: FormData, signal?: AbortSignal) =>
    api.post(`/meetings/${id}/upload-transcript`, formData, {
      headers: { 'Content-Type': 'multipart/form-data' },
      signal,
    }),

  cancel: (id: string) => api.post(`/meetings/${id}/cancel`),

  stats: () => api.get('/meetings/stats'),

  dispatch: (id: string, options: { send_tasks: boolean; send_followups: boolean; send_summary: boolean; send_report: boolean }) =>
    api.post(`/meetings/${id}/dispatch`, options),

  getSummary: (id: string) => api.get(`/meetings/${id}/summary`),

  getReport: (id: string) => api.get(`/meetings/${id}/summary/report`),

  getInsights: (id: string) => api.get(`/meetings/${id}/insights`),

  getAttendance: (id: string) => api.get(`/meetings/${id}/attendance`),

  addAttendees: (id: string, attendees: { name: string | null; email: string }[]) =>
    api.post(`/meetings/${id}/attendance`, attendees),

  importAttendees: (id: string, file: File) => {
    const form = new FormData()
    form.append('file', file)
    return api.post(`/meetings/${id}/attendance/import`, form, {
      headers: { 'Content-Type': 'multipart/form-data' },
    })
  },
}

export const transcriptsApi = {
  list: (meetingId: string, page = 1, pageSize = 50) =>
    api.get(`/meetings/${meetingId}/transcript`, {
      params: { page, page_size: pageSize },
    }),

  formatted: (meetingId: string) =>
    api.get(`/meetings/${meetingId}/transcript/formatted`),
}

export const speakersApi = {
  unmapped: (meetingId: string) =>
    api.get(`/meetings/${meetingId}/speakers/unmapped`),

  all: (meetingId: string) => api.get(`/meetings/${meetingId}/speakers`),

  submitMappings: (
    meetingId: string,
    mappings: { speaker_label: string; email: string }[]
  ) => api.post(`/meetings/${meetingId}/speakers/mappings`, { mappings }),
}

<<<<<<< HEAD
export const calendarApi = {
  // Connected accounts
  listAccounts: () =>
    api.get('/calendar/accounts'),

  disconnectAccount: (accountId: string) =>
    api.delete(`/calendar/accounts/${accountId}`),

  // OAuth
  getGoogleAuthUrl: () =>
    api.get('/calendar/google/auth'),

  getMicrosoftAuthUrl: () =>
    api.get('/calendar/microsoft/auth'),

  // Events
  listEvents: (page = 1, pageSize = 50, filter?: 'upcoming' | 'past') =>
    api.get('/calendar/events', { params: { page, page_size: pageSize, filter } }),

  getEvent: (eventId: string) =>
    api.get(`/calendar/events/${eventId}`),

  // Sync
  sync: () =>
    api.post('/calendar/sync'),

  // Process → Meeting
  processEvent: (eventId: string) =>
    api.post(`/calendar/events/${eventId}/process`),
}

export const subscriptionApi = {
  current: () => api.get('/subscription/current'),

  usage: () => api.get('/subscription/usage'),

  plans: () => api.get('/subscription/plans'),

  mockUpgrade: (planId: string, billingCycle = 'mock') =>
    api.post('/subscription/mock-upgrade', { plan_id: planId, billing_cycle: billingCycle }),

  mockDowngrade: (planId: string) =>
    api.post('/subscription/mock-downgrade', { plan_id: planId, billing_cycle: 'mock' }),

  checkFeature: (feature: string) =>
    api.post('/subscription/check-feature', { feature }),
}

=======
>>>>>>> 5fd675c45c08beec6f72ed8326bc851513e11cc6
export const tasksApi = {
  list: (meetingId: string, page = 1, pageSize = 50) =>
    api.get(`/meetings/${meetingId}/tasks`, {
      params: { page, page_size: pageSize },
    }),

  get: (taskId: string) => api.get(`/tasks/${taskId}`),

  update: (taskId: string, data: Partial<{ description: string; assignee_email: string; due_date: string; status: string }>) =>
    api.patch(`/tasks/${taskId}`, data),

  approve: (taskId: string) => api.post(`/tasks/${taskId}/approve`),

  approveAll: (meetingId: string, minConfidence = 0.6) =>
    api.post(`/meetings/${meetingId}/tasks/approve-all`, {
      min_confidence: minConfidence,
    }),

  history: (taskId: string) => api.get(`/tasks/${taskId}/history`),

  validateToken: (token: string) =>
    api.get('/tasks/update', { params: { token } }),

  applyTokenUpdate: (token: string, status: string, comment?: string) =>
    api.patch('/tasks/update', { status, comment }, { params: { token } }),
}

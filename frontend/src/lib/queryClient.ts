import { QueryClient } from '@tanstack/react-query'

export const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      staleTime: 1000 * 30,          // 30 seconds — data considered fresh
      gcTime: 1000 * 60 * 5,         // 5 minutes — keep in cache after unmount
      retry: (failureCount, error: unknown) => {
        // Don't retry 4xx client errors
        const status = (error as { response?: { status?: number } })?.response?.status
        if (status && status >= 400 && status < 500) return false
        return failureCount < 2
      },
      refetchOnWindowFocus: false,
    },
    mutations: {
      retry: false,
    },
  },
})

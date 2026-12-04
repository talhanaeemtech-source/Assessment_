import { QueryClient } from '@tanstack/react-query'

export function createQueryClient(): QueryClient {
  return new QueryClient({
    defaultOptions: {
      queries: { retry: 1, refetchOnWindowFocus: false, staleTime: 60_000 },
      // Analyses hit rate-limited providers; never retry a mutation automatically.
      mutations: { retry: false },
    },
  })
}

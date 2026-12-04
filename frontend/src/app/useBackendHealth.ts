import { useQuery } from '@tanstack/react-query'
import { z } from 'zod'

import { apiRequest } from '@/lib/api-client'

const healthSchema = z.object({ status: z.literal('ok') })

/**
 * Pings the API on page load. On free hosting this also wakes a sleeping backend, so
 * the first analysis is not slowed down by a cold start.
 */
export function useBackendHealth() {
  return useQuery({
    queryKey: ['health'],
    queryFn: ({ signal }) =>
      apiRequest('health/', { schema: healthSchema, signal, timeoutMs: 75_000 }),
    retry: 2,
    staleTime: Infinity,
  })
}

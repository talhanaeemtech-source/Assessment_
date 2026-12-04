import { useMutation } from '@tanstack/react-query'

import { analyzeTrip } from '../api/trip-api'
import type { AnalyzeTripRequest } from '../types'

export function useAnalyzeTrip() {
  return useMutation({
    mutationKey: ['analyze-trip'],
    mutationFn: (request: AnalyzeTripRequest) => analyzeTrip(request),
  })
}

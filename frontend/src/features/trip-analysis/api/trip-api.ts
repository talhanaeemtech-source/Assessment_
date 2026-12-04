import { apiRequest } from '@/lib/api-client'

import { analysisSchema, placeSearchSchema } from '../schemas/analysis'
import type { AnalyzeTripRequest, Place, TripAnalysis } from '../types'

/** Long trips call ORS several times plus Open-Meteo; allow for a cold-started backend. */
const ANALYSIS_TIMEOUT_MS = 90_000

export function analyzeTrip(body: AnalyzeTripRequest, signal?: AbortSignal): Promise<TripAnalysis> {
  return apiRequest('trips/analyze/', {
    method: 'POST',
    body,
    schema: analysisSchema,
    signal,
    timeoutMs: ANALYSIS_TIMEOUT_MS,
  })
}

export async function searchPlaces(query: string, signal?: AbortSignal): Promise<Place[]> {
  const data = await apiRequest('geocoding/search/', {
    query: { q: query },
    schema: placeSearchSchema,
    signal,
    timeoutMs: 15_000,
  })
  return data.results
}

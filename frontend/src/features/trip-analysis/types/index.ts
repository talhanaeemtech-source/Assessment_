import type { z } from 'zod'

import type {
  analysisSchema,
  checkpointSchema,
  placeSchema,
  recommendationSchema,
  riskLevelSchema,
  routeSchema,
} from '../schemas/analysis'

export type RiskLevel = z.infer<typeof riskLevelSchema>
export type Checkpoint = z.infer<typeof checkpointSchema>
export type RouteAnalysis = z.infer<typeof routeSchema>
export type Recommendation = z.infer<typeof recommendationSchema>
export type TripAnalysis = z.infer<typeof analysisSchema>
export type Place = z.infer<typeof placeSchema>

export interface AnalyzeTripRequest {
  origin: { lat: number; lon: number; label: string }
  destination: { lat: number; lon: number; label: string }
  departure_time: string
  load_weight_lb: number
  checkpoint_interval_miles: number
}

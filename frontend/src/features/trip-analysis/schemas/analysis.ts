import { z } from 'zod'

/**
 * Runtime schema for POST /api/v1/trips/analyze/ (see docs/API.md, v1).
 * The backend is the source of truth for every risk value and ranking. The UI only
 * displays what this schema accepts.
 */
export const riskLevelSchema = z.enum(['low', 'moderate', 'high', 'severe', 'no_travel', 'unknown'])
export const knownRiskLevelSchema = riskLevelSchema.exclude(['unknown'])

const position = z.tuple([z.number(), z.number()])
const nullableNumber = z.number().nullable()

export const checkpointSchema = z.object({
  index: z.number().int(),
  position,
  distance_miles: z.number(),
  segment_miles: z.number(),
  is_origin: z.boolean(),
  is_destination: z.boolean(),
  eta: z.string(),
  forecast_time: z.string(),
  precipitation_period_end: z.string(),
  weather: z.object({
    wind_mph: nullableNumber,
    gust_mph: nullableNumber,
    rain_in_per_hr: nullableNumber,
    snow_in_per_hr: nullableNumber,
    temperature_f: nullableNumber,
  }),
  risk: z.object({
    wind: riskLevelSchema,
    wind_before_load_rules: riskLevelSchema,
    rain: riskLevelSchema,
    snow: riskLevelSchema,
    overall: riskLevelSchema,
    driving_hazard: z.enum(['wind', 'rain', 'snow']).nullable(),
    load_rule_applied: z.string().nullable(),
    data_complete: z.boolean(),
  }),
})

export const routeSchema = z.object({
  id: z.string(),
  label: z.string(),
  rank: z.number().int(),
  source: z.enum(['primary', 'native_alternative', 'via_point_alternative']),
  provider: z.string(),
  is_eligible: z.boolean(),
  distance_miles: z.number(),
  duration_hours: z.number(),
  geometry: z.array(position),
  summary: z.object({
    miles_by_level: z.record(riskLevelSchema, z.number()),
    average_risk_score: nullableNumber,
    max_level: riskLevelSchema,
    has_no_travel: z.boolean(),
    unknown_miles: z.number(),
    checkpoint_count: z.number().int(),
    incomplete_checkpoint_count: z.number().int(),
  }),
  checkpoints: z.array(checkpointSchema),
  warnings: z.array(z.string()),
})

export const recommendationSchema = z.object({
  status: z.enum(['recommended', 'recommended_with_caution', 'no_safe_route']),
  route_id: z.string().nullable(),
  deciding_criterion: z.string().nullable(),
  reason: z.string(),
  cautions: z.array(z.string()),
  ranked_route_ids: z.array(z.string()),
  ineligible_route_ids: z.array(z.string()),
})

export const analysisSchema = z.object({
  api_version: z.literal('v1'),
  request_id: z.string(),
  status: z.enum(['complete', 'partial']),
  input: z.object({
    origin: z.object({ label: z.string(), position }),
    destination: z.object({ label: z.string(), position }),
    departure_time: z.string(),
    load_weight_lb: z.number(),
    checkpoint_interval_miles: z.number(),
  }),
  routing: z.object({ strategy: z.string(), route_count: z.number().int() }),
  forecast: z.object({
    window_start: z.string(),
    window_end: z.string(),
    slider_hours: z.number().int(),
  }),
  recommendation: recommendationSchema,
  routes: z.array(routeSchema),
  heatmap: z.object({
    start_time: z.string(),
    step_hours: z.number(),
    level_codes: z.array(knownRiskLevelSchema),
    points: z.array(z.object({ position, levels: z.array(z.number().int().nullable()) })),
  }),
  warnings: z.array(z.string()),
  limitations: z.array(z.string()),
})

export const placeSchema = z.object({ label: z.string(), lat: z.number(), lon: z.number() })
export const placeSearchSchema = z.object({ results: z.array(placeSchema) })

import type { Checkpoint, RiskLevel, RouteAnalysis, TripAnalysis } from '../types'

type Miles = Partial<Record<RiskLevel, number>>

function checkpoint(index: number, overall: RiskLevel = 'low', complete = true): Checkpoint {
  return {
    index,
    position: [41.88, -87.66 - index],
    distance_miles: index * 25,
    segment_miles: 25,
    is_origin: index === 0,
    is_destination: false,
    eta: '2026-12-06T15:00:00Z',
    forecast_time: '2026-12-06T15:00:00Z',
    precipitation_period_end: '2026-12-06T15:00:00Z',
    weather: complete
      ? { wind_mph: 8, gust_mph: 15, rain_in_per_hr: 0, snow_in_per_hr: 0, temperature_f: 40 }
      : { wind_mph: null, gust_mph: null, rain_in_per_hr: null, snow_in_per_hr: null, temperature_f: null },
    risk: {
      wind: complete ? overall : 'unknown',
      wind_before_load_rules: complete ? overall : 'unknown',
      rain: complete ? 'low' : 'unknown',
      snow: complete ? 'low' : 'unknown',
      overall,
      driving_hazard: overall === 'low' || overall === 'unknown' ? null : 'wind',
      load_rule_applied: null,
      data_complete: complete,
    },
  }
}

export function makeRoute(
  id: string,
  rank: number,
  miles: Miles = { low: 1000 },
  overrides: Partial<RouteAnalysis> = {},
): RouteAnalysis {
  const levels: RiskLevel[] = ['low', 'moderate', 'high', 'severe', 'no_travel', 'unknown']
  const milesByLevel = Object.fromEntries(levels.map((l) => [l, miles[l] ?? 0])) as Record<RiskLevel, number>
  const total = Object.values(milesByLevel).reduce((a, b) => a + b, 0)
  const unknown = milesByLevel.unknown
  const maxLevel = [...levels].reverse().find((l) => l !== 'unknown' && milesByLevel[l] > 0) ?? 'unknown'
  return {
    id,
    label: `Route ${id.split('-')[1]}`,
    rank,
    source: rank === 1 ? 'primary' : 'via_point_alternative',
    provider: 'openrouteservice',
    is_eligible: milesByLevel.no_travel === 0,
    distance_miles: total,
    duration_hours: 19.12 + rank,
    geometry: [
      [41.88, -87.66],
      [39.74, -104.99],
    ],
    summary: {
      miles_by_level: milesByLevel,
      average_risk_score: unknown === total ? null : 0.25,
      max_level: maxLevel,
      has_no_travel: milesByLevel.no_travel > 0,
      unknown_miles: unknown,
      checkpoint_count: 3,
      incomplete_checkpoint_count: unknown > 0 ? 1 : 0,
    },
    checkpoints: [checkpoint(0), checkpoint(1, maxLevel), checkpoint(2, unknown > 0 ? 'unknown' : 'low', unknown === 0)],
    warnings: [],
    ...overrides,
  }
}

export function makeAnalysis(overrides: Partial<TripAnalysis> = {}): TripAnalysis {
  return {
    api_version: 'v1',
    request_id: 'req-123',
    status: 'complete',
    input: {
      origin: { label: 'Chicago, IL, USA', position: [41.879, -87.66] },
      destination: { label: 'Denver, CO, USA', position: [39.741, -104.986] },
      departure_time: '2026-12-06T14:00:00Z',
      load_weight_lb: 38000,
      checkpoint_interval_miles: 25,
    },
    routing: { strategy: 'via_points', route_count: 3 },
    forecast: { window_start: '2026-12-06T13:00:00Z', window_end: '2026-12-08T15:00:00Z', slider_hours: 48 },
    recommendation: {
      status: 'recommended',
      route_id: 'route-1',
      deciding_criterion: 'duration',
      reason: 'Route 1 is recommended: shortest travel time (19.1 h vs 20.3 h on Route 3).',
      cautions: [],
      ranked_route_ids: ['route-1', 'route-3', 'route-2'],
      ineligible_route_ids: [],
    },
    routes: [makeRoute('route-1', 1), makeRoute('route-3', 2, { low: 1022.8 }), makeRoute('route-2', 3, { low: 1110.6 })],
    heatmap: {
      start_time: '2026-12-06T14:00:00Z',
      step_hours: 1,
      level_codes: ['low', 'moderate', 'high', 'severe', 'no_travel'],
      points: [{ position: [41.9, -87.7], levels: Array.from({ length: 49 }, () => 0) }],
    },
    warnings: [],
    limitations: ['ETAs are proportional to distance over the routing provider\'s total duration.'],
    ...overrides,
  }
}

import type { Checkpoint, RiskLevel, TripAnalysis } from '../types'
import { RISK_COLOR } from './risk'

/**
 * Presentation helpers for the map. Every risk value shown here comes from the backend;
 * nothing in this module classifies weather.
 */

type Heatmap = TripAnalysis['heatmap']

/** Route line colours avoid the risk palette so a line is never mistaken for a risk level. */
const ROUTE_STYLES = [
  { color: '#2563eb', dashArray: undefined },
  { color: '#0891b2', dashArray: '10 8' },
  { color: '#334155', dashArray: '2 8' },
] as const

export interface RouteStyle {
  color: string
  dashArray: string | undefined
}

/** Style by provider order (position in `analysis.routes`), so colours stay stable. */
export function routeStyle(providerIndex: number): RouteStyle {
  return ROUTE_STYLES[providerIndex % ROUTE_STYLES.length] ?? ROUTE_STYLES[0]
}

/** Number of slider steps the payload actually covers (never more than the frames sent). */
export function heatmapFrameCount(heatmap: Heatmap): number {
  return heatmap.points.reduce((max, point) => Math.max(max, point.levels.length), 0)
}

/** Level of one heatmap point at slider hour `hour`. Missing data stays Unknown (OD-3). */
export function heatmapLevelAt(heatmap: Heatmap, levels: readonly (number | null)[], hour: number): RiskLevel {
  const frame = Math.round(hour / heatmap.step_hours)
  const code = levels[frame]
  if (code === null || code === undefined) return 'unknown'
  return heatmap.level_codes[code] ?? 'unknown'
}

/** Absolute time of slider hour `hour` (the heatmap starts at the departure time). */
export function heatmapFrameTime(heatmap: Heatmap, hour: number): string {
  return new Date(Date.parse(heatmap.start_time) + hour * 3_600_000).toISOString()
}

export interface MarkerStyle {
  radius: number
  color: string
  weight: number
  fillColor: string
  fillOpacity: number
  dashArray: string | undefined
}

/**
 * Checkpoint markers grow and gain a heavier outline as risk rises, so High, Severe and
 * No Travel differ by size and outline as well as colour. Unknown is hollow and dashed:
 * missing data must never look like a safe (Low) checkpoint.
 */
export function checkpointMarkerStyle(level: RiskLevel): MarkerStyle {
  const fill = RISK_COLOR[level]
  // Unknown uses its own dark dashed outline below, not the palette grey, to stay visible on tiles.
  switch (level) {
    case 'low':
      return { radius: 5, color: '#ffffff', weight: 1.5, fillColor: fill, fillOpacity: 1, dashArray: undefined }
    case 'moderate':
      return { radius: 6, color: '#ffffff', weight: 1.5, fillColor: fill, fillOpacity: 1, dashArray: undefined }
    case 'high':
      return { radius: 7, color: '#1e293b', weight: 2, fillColor: fill, fillOpacity: 1, dashArray: undefined }
    case 'severe':
      return { radius: 8, color: '#1e293b', weight: 2.5, fillColor: fill, fillOpacity: 1, dashArray: undefined }
    case 'no_travel':
      return { radius: 9, color: '#000000', weight: 3.5, fillColor: fill, fillOpacity: 1, dashArray: undefined }
    case 'unknown':
      return { radius: 7, color: '#334155', weight: 2.5, fillColor: '#ffffff', fillOpacity: 1, dashArray: '3 2' }
  }
}

export interface AreaStyle {
  color: string
  weight: number
  fillColor: string
  fillOpacity: number
  dashArray: string | undefined
}

/** Heatmap cell style. Unknown is a pale grey with a dashed outline, distinct from Low green. */
export function heatmapAreaStyle(level: RiskLevel): AreaStyle {
  if (level === 'unknown') {
    return { color: RISK_COLOR.unknown, weight: 1, fillColor: RISK_COLOR.unknown, fillOpacity: 0.12, dashArray: '4 4' }
  }
  return {
    color: RISK_COLOR[level],
    weight: 0,
    fillColor: RISK_COLOR[level],
    fillOpacity: level === 'low' ? 0.18 : 0.42,
    dashArray: undefined,
  }
}

/** Count of checkpoints per overall level, as reported by the backend. */
export function countCheckpointLevels(levels: readonly RiskLevel[]): Partial<Record<RiskLevel, number>> {
  const counts: Partial<Record<RiskLevel, number>> = {}
  for (const level of levels) counts[level] = (counts[level] ?? 0) + 1
  return counts
}

export function checkpointTitle(checkpoint: Checkpoint): string {
  if (checkpoint.is_origin) return 'Origin'
  if (checkpoint.is_destination) return 'Destination'
  return `Checkpoint ${checkpoint.index}`
}

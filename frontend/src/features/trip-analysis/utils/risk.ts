import type { RiskLevel } from '../types'

/** Presentation only: labels and colours. Classification happens in the backend. */
export const RISK_LEVELS: readonly RiskLevel[] = [
  'low',
  'moderate',
  'high',
  'severe',
  'no_travel',
  'unknown',
] as const

export const RISK_LABEL: Record<RiskLevel, string> = {
  low: 'Low',
  moderate: 'Moderate',
  high: 'High',
  severe: 'Severe',
  no_travel: 'No Travel',
  unknown: 'Unknown',
}

/** Matches the --color-risk-* tokens in styles/index.css (also used by Leaflet layers). */
export const RISK_COLOR: Record<RiskLevel, string> = {
  low: '#16a34a',
  moderate: '#ca8a04',
  high: '#ea580c',
  severe: '#dc2626',
  no_travel: '#7e22ce',
  unknown: '#64748b',
}

export const RISK_BADGE_CLASS: Record<RiskLevel, string> = {
  low: 'bg-risk-low/10 text-green-800 ring-risk-low/30',
  moderate: 'bg-risk-moderate/10 text-yellow-800 ring-risk-moderate/30',
  high: 'bg-risk-high/10 text-orange-800 ring-risk-high/30',
  severe: 'bg-risk-severe/10 text-red-800 ring-risk-severe/30',
  no_travel: 'bg-risk-no-travel/10 text-purple-800 ring-risk-no-travel/30',
  unknown: 'bg-risk-unknown/10 text-slate-700 ring-risk-unknown/30',
}

export const ROUTE_SOURCE_LABEL = {
  primary: 'Primary route',
  native_alternative: 'Provider alternative',
  via_point_alternative: 'Via-point alternative',
} as const

import { AlertTriangle, Ban, Clock, Gauge, Star } from 'lucide-react'

import { cn } from '@/lib/utils'

import type { RouteAnalysis } from '../types'
import type { RouteStyle } from '../utils/map'
import { formatDuration, formatMiles } from '../utils/format'
import { RISK_LABEL, ROUTE_SOURCE_LABEL } from '../utils/risk'
import { RiskBadge } from './RiskBadge'
import { RiskMilesBar } from './RiskMilesBar'

interface RouteCardProps {
  route: RouteAnalysis
  isRecommended: boolean
  isSelected: boolean
  onSelect: (routeId: string) => void
  /** Line style of this route on the map, shown as a swatch so card and line are easy to match. */
  lineStyle?: RouteStyle
}

export function RouteCard({ route, isRecommended, isSelected, onSelect, lineStyle }: RouteCardProps) {
  const { summary } = route
  const incomplete = summary.unknown_miles > 0 || summary.incomplete_checkpoint_count > 0

  return (
    <article
      id={`route-card-${route.id}`}
      aria-label={`${route.label}, rank ${route.rank}`}
      className={cn(
        'rounded-lg border bg-white shadow-sm transition-shadow',
        isSelected ? 'border-slate-900 ring-2 ring-slate-900' : 'border-slate-200 hover:shadow-md',
        !route.is_eligible && 'bg-slate-50',
      )}
    >
      <button
        type="button"
        aria-pressed={isSelected}
        onClick={() => onSelect(route.id)}
        className="w-full rounded-lg p-4 text-left focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-slate-900"
      >
        <div className="flex flex-wrap items-center gap-2">
          <span className="flex size-6 items-center justify-center rounded-full bg-slate-900 text-xs font-semibold text-white">
            {route.rank}
          </span>
          <h3 className="text-sm font-semibold text-slate-900">{route.label}</h3>
          {lineStyle && (
            <svg aria-hidden width="28" height="8" viewBox="0 0 28 8" className="shrink-0">
              <line x1="2" y1="4" x2="26" y2="4" stroke={lineStyle.color} strokeWidth="4" strokeLinecap="round" strokeDasharray={lineStyle.dashArray} />
            </svg>
          )}
          {isRecommended && (
            <span className="inline-flex items-center gap-1 rounded-full bg-green-600 px-2 py-0.5 text-xs font-medium text-white">
              <Star aria-hidden className="size-3" /> Recommended
            </span>
          )}
          {!route.is_eligible && (
            <span className="inline-flex items-center gap-1 rounded-full bg-purple-700 px-2 py-0.5 text-xs font-medium text-white">
              <Ban aria-hidden className="size-3" /> Not eligible: No Travel conditions
            </span>
          )}
          <span className="ml-auto text-xs text-slate-500">{ROUTE_SOURCE_LABEL[route.source]}</span>
        </div>

        <div className="mt-3 flex flex-wrap items-center gap-x-4 gap-y-1 text-sm text-slate-700">
          <span className="inline-flex items-center gap-1">
            <Gauge aria-hidden className="size-4 text-slate-400" />
            {formatMiles(route.distance_miles)}
          </span>
          <span className="inline-flex items-center gap-1">
            <Clock aria-hidden className="size-4 text-slate-400" />
            {formatDuration(route.duration_hours)}
          </span>
          <span className="inline-flex items-center gap-1.5">
            <span className="text-slate-500">Worst:</span> <RiskBadge level={summary.max_level} />
          </span>
          <span className="text-slate-500">
            Avg risk:{' '}
            <span className="font-medium text-slate-800">
              {summary.average_risk_score === null ? 'Unknown' : summary.average_risk_score.toFixed(2)}
            </span>
            <span className="sr-only"> on a scale where 0 is {RISK_LABEL.low} and 4 is {RISK_LABEL.no_travel}</span>
          </span>
        </div>

        <div className="mt-3">
          <RiskMilesBar summary={summary} />
        </div>

        {incomplete && (
          <p className="mt-3 flex items-start gap-1.5 rounded-md bg-slate-100 px-2 py-1.5 text-xs text-slate-700">
            <AlertTriangle aria-hidden className="mt-0.5 size-3.5 shrink-0 text-amber-600" />
            Forecast incomplete: {summary.incomplete_checkpoint_count} of {summary.checkpoint_count}{' '}
            checkpoints lack full data ({formatMiles(summary.unknown_miles)} of Unknown risk).
          </p>
        )}
        {route.warnings.length > 0 && (
          <ul className="mt-2 space-y-0.5 text-xs text-slate-500">
            {route.warnings.map((warning) => (
              <li key={warning}>Routing note: {warning}</li>
            ))}
          </ul>
        )}
      </button>
    </article>
  )
}

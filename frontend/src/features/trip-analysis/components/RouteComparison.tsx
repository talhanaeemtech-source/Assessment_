import type { TripAnalysis } from '../types'
import { routeStyle } from '../utils/map'
import { RouteCard } from './RouteCard'

interface RouteComparisonProps {
  analysis: TripAnalysis
  selectedRouteId: string | null
  onSelectRoute: (routeId: string) => void
}

export function RouteComparison({ analysis, selectedRouteId, onSelectRoute }: RouteComparisonProps) {
  const routes = [...analysis.routes].sort((a, b) => a.rank - b.rank)
  const count = routes.length
  return (
    <section aria-labelledby="route-comparison-heading" className="flex flex-col gap-3">
      <div className="flex items-baseline justify-between">
        <h2 id="route-comparison-heading" className="text-sm font-semibold text-slate-900">
          Route options
        </h2>
        <span className="text-xs text-slate-500">
          {count} distinct route{count === 1 ? '' : 's'} found{count < 3 ? ' (3 requested)' : ''}
        </span>
      </div>
      <p className="text-xs text-slate-500">Select a route here or on the map to see its checkpoints.</p>
      {routes.map((route) => (
        <RouteCard
          key={route.id}
          route={route}
          isRecommended={route.id === analysis.recommendation.route_id}
          isSelected={route.id === selectedRouteId}
          onSelect={onSelectRoute}
          lineStyle={routeStyle(analysis.routes.indexOf(route))}
        />
      ))}
    </section>
  )
}

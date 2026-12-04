import { Loader2 } from 'lucide-react'
import { useRef, useState } from 'react'

import { Alert } from '@/components/ui/alert'
import { Card } from '@/components/ui/card'

import { useAnalyzeTrip } from '../hooks/useAnalyzeTrip'
import type { AnalyzeTripRequest, TripAnalysis } from '../types'
import { describeError, serverFieldErrors } from '../utils/errors'
import { AnalysisNotices } from './AnalysisNotices'
import { CheckpointTable } from './CheckpointTable'
import type { CheckpointFocus } from './map/TripMap'
import { MapPanel } from './MapPanel'
import { RecommendationBanner } from './RecommendationBanner'
import { RouteComparison } from './RouteComparison'
import { TripForm } from './TripForm'
import { TripSummary } from './TripSummary'

function defaultRouteId(analysis: TripAnalysis): string | null {
  return analysis.recommendation.route_id ?? analysis.routes[0]?.id ?? null
}

/** Selection is tied to the analysis it was made in, so a new result starts on its recommended route. */
interface RouteSelection {
  requestId: string
  routeId: string
}

function scrollIntoViewIfPossible(element: Element | null) {
  element?.scrollIntoView?.({ block: 'nearest', behavior: 'smooth' })
}

export function TripAnalysisPage() {
  const analyze = useAnalyzeTrip()
  const [selection, setSelection] = useState<RouteSelection | null>(null)
  const [checkpointFocus, setCheckpointFocus] = useState<CheckpointFocus | null>(null)
  const mapRef = useRef<HTMLDivElement>(null)
  const analysis = analyze.isPending ? undefined : analyze.data

  const selectedRouteId = analysis
    ? selection?.requestId === analysis.request_id
      ? selection.routeId
      : defaultRouteId(analysis)
    : null
  const selectedRoute = analysis?.routes.find((r) => r.id === selectedRouteId)

  function selectRoute(routeId: string) {
    if (!analysis) return
    setSelection({ requestId: analysis.request_id, routeId })
    setCheckpointFocus(null)
  }

  function selectRouteFromMap(routeId: string) {
    selectRoute(routeId)
    scrollIntoViewIfPossible(document.getElementById(`route-card-${routeId}`))
  }

  function showCheckpoint(index: number) {
    setCheckpointFocus({ index, nonce: Date.now() })
    scrollIntoViewIfPossible(mapRef.current)
  }

  const error = analyze.isError ? describeError(analyze.error) : null

  return (
    <div className="mx-auto grid w-full max-w-7xl grid-cols-1 items-start gap-4 p-4 lg:grid-cols-[minmax(0,30rem)_minmax(0,1fr)] lg:grid-rows-[auto_auto_auto_auto_1fr]">
      <Card className="p-4 lg:col-start-1">
        <TripForm
          onSubmit={(request: AnalyzeTripRequest) => analyze.mutate(request)}
          isSubmitting={analyze.isPending}
          serverFieldErrors={serverFieldErrors(analyze.error)}
        />
      </Card>

      <div className="flex flex-col gap-4 empty:hidden lg:col-start-1">
        {analyze.isPending && (
          <Alert tone="info" className="flex items-center gap-2" aria-live="polite">
            <Loader2 aria-hidden className="size-4 animate-spin" />
            Finding truck routes and matching hourly forecasts to each checkpoint… Long trips can take
            several seconds.
          </Alert>
        )}
        {error && (
          <Alert tone="danger">
            <p className="font-semibold">{error.title}</p>
            <p>{error.message}</p>
            {error.requestId && <p className="mt-1 text-xs opacity-75">Reference: {error.requestId}</p>}
          </Alert>
        )}
        {analysis && (
          <section aria-label="Analysis results" className="flex flex-col gap-4">
            <RecommendationBanner recommendation={analysis.recommendation} routes={analysis.routes} />
            <TripSummary analysis={analysis} />
            <AnalysisNotices analysis={analysis} />
          </section>
        )}
      </div>

      {/* Mobile: map follows the recommendation. Desktop: sticky in the right column. */}
      <div
        ref={mapRef}
        className="scroll-mt-4 lg:sticky lg:top-4 lg:col-start-2 lg:row-span-5 lg:row-start-1 lg:h-[calc(100dvh-5.5rem)]"
      >
        <MapPanel
          analysis={analysis}
          selectedRouteId={selectedRouteId}
          onSelectRoute={selectRouteFromMap}
          checkpointFocus={checkpointFocus}
          className="h-[min(85dvh,44rem)] lg:h-full"
        />
      </div>

      {analysis && (
        <div className="lg:col-start-1">
          <RouteComparison analysis={analysis} selectedRouteId={selectedRouteId} onSelectRoute={selectRoute} />
        </div>
      )}
      {selectedRoute && (
        <div className="lg:col-start-1">
          <CheckpointTable key={`${analysis?.request_id}-${selectedRoute.id}`} route={selectedRoute} onShowOnMap={showCheckpoint} />
        </div>
      )}
    </div>
  )
}

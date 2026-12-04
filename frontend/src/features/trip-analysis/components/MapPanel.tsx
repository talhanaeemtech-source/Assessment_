import { Loader2 } from 'lucide-react'
import { lazy, Suspense, useState } from 'react'

import { cn } from '@/lib/utils'

import type { TripAnalysis } from '../types'
import { heatmapFrameCount } from '../utils/map'
import { ForecastSlider } from './ForecastSlider'
import type { CheckpointFocus } from './map/TripMap'
import { RiskLegend } from './RiskLegend'

// Leaflet is loaded on demand so the form renders without waiting for the map bundle.
const TripMap = lazy(() => import('./map/TripMap'))

interface MapPanelProps {
  analysis: TripAnalysis | undefined
  selectedRouteId: string | null
  onSelectRoute: (routeId: string) => void
  checkpointFocus: CheckpointFocus | null
  className?: string
}

export function MapPanel({ analysis, selectedRouteId, onSelectRoute, checkpointFocus, className }: MapPanelProps) {
  const [hour, setHour] = useState(0)
  const [showHeatmap, setShowHeatmap] = useState(true)
  const [lastRequestId, setLastRequestId] = useState<string | undefined>(undefined)
  // Reset the slider to departure when a new analysis arrives.
  if (analysis?.request_id !== lastRequestId) {
    setLastRequestId(analysis?.request_id)
    setHour(0)
  }
  const maxHours = analysis ? Math.min(analysis.forecast.slider_hours, Math.max(heatmapFrameCount(analysis.heatmap) - 1, 0)) : 48

  return (
    <section aria-labelledby="map-heading" className={cn('flex flex-col gap-3 rounded-lg border border-slate-200 bg-white p-3 shadow-sm', className)}>
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h2 id="map-heading" className="text-sm font-semibold text-slate-900">
          Route map
        </h2>
        <label className="flex cursor-pointer items-center gap-2 text-sm text-slate-700">
          <input
            type="checkbox"
            checked={showHeatmap}
            onChange={(event) => setShowHeatmap(event.target.checked)}
            className="size-4 accent-slate-900"
          />
          Weather heatmap
        </label>
      </div>
      <p id="map-help" className="sr-only">
        Interactive map. Select routes with the route cards; checkpoint details are also listed in the checkpoint
        table. Use arrow keys to pan and plus or minus to zoom when the map has focus.
      </p>
      <div className="relative min-h-80 flex-1 overflow-hidden rounded-md bg-slate-100" aria-describedby="map-help">
        <Suspense
          fallback={
            <div className="flex size-full items-center justify-center gap-2 text-sm text-slate-500">
              <Loader2 aria-hidden className="size-4 animate-spin" /> Loading map…
            </div>
          }
        >
          <TripMap
            analysis={analysis}
            selectedRouteId={selectedRouteId}
            onSelectRoute={onSelectRoute}
            showHeatmap={showHeatmap}
            hour={hour}
            checkpointFocus={checkpointFocus}
          />
        </Suspense>
        {!analysis && (
          <div className="pointer-events-none absolute inset-x-0 bottom-3 z-[1000] mx-auto w-fit rounded-md bg-white/90 px-3 py-1.5 text-xs text-slate-600 shadow">
            Routes, checkpoints and the weather heatmap appear here after analysis.
          </div>
        )}
      </div>
      {showHeatmap && (
        <ForecastSlider
          maxHours={maxHours}
          startTime={analysis?.heatmap.start_time ?? null}
          value={Math.min(hour, maxHours)}
          onChange={setHour}
          disabled={!analysis}
        />
      )}
      <RiskLegend showHeatmap={showHeatmap} />
    </section>
  )
}

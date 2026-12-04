import { Loader2 } from 'lucide-react'
import { useState } from 'react'

import { Alert } from '@/components/ui/alert'
import { Card } from '@/components/ui/card'

import { useAnalyzeTrip } from '../hooks/useAnalyzeTrip'
import type { AnalyzeTripRequest, TripAnalysis } from '../types'
import { describeError, serverFieldErrors } from '../utils/errors'
import { AnalysisNotices } from './AnalysisNotices'
import { RecommendationBanner } from './RecommendationBanner'
import { RouteComparison } from './RouteComparison'
import { TripForm } from './TripForm'
import { TripSummary } from './TripSummary'

function defaultRouteId(analysis: TripAnalysis): string | null {
  return analysis.recommendation.route_id ?? analysis.routes[0]?.id ?? null
}

export function TripAnalysisPage() {
  const analyze = useAnalyzeTrip()
  const [selectedRouteId, setSelectedRouteId] = useState<string | null>(null)
  const analysis = analyze.data

  function submit(request: AnalyzeTripRequest) {
    analyze.mutate(request, {
      onSuccess: (data) => setSelectedRouteId(defaultRouteId(data)),
    })
  }

  const error = analyze.isError ? describeError(analyze.error) : null

  return (
    <div className="mx-auto flex w-full max-w-2xl flex-col gap-4 p-4">
      <Card className="p-4">
        <TripForm
          onSubmit={submit}
          isSubmitting={analyze.isPending}
          serverFieldErrors={serverFieldErrors(analyze.error)}
        />
      </Card>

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

      {analysis && !analyze.isPending && (
        <section aria-label="Analysis results" className="flex flex-col gap-4">
          <RecommendationBanner recommendation={analysis.recommendation} routes={analysis.routes} />
          <TripSummary analysis={analysis} />
          <AnalysisNotices analysis={analysis} />
          <RouteComparison
            analysis={analysis}
            selectedRouteId={selectedRouteId}
            onSelectRoute={setSelectedRouteId}
          />
        </section>
      )}
    </div>
  )
}

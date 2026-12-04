import { AlertTriangle, CheckCircle2, OctagonX } from 'lucide-react'

import { Alert } from '@/components/ui/alert'

import type { Recommendation, RouteAnalysis } from '../types'

export function RecommendationBanner({
  recommendation,
  routes,
}: {
  recommendation: Recommendation
  routes: RouteAnalysis[]
}) {
  const route = routes.find((r) => r.id === recommendation.route_id)

  if (recommendation.status === 'no_safe_route') {
    return (
      <Alert tone="danger" aria-live="polite" className="flex gap-3">
        <OctagonX aria-hidden className="mt-0.5 size-5 shrink-0" />
        <div>
          <p className="font-semibold">No safe route available</p>
          <p className="mt-1">{recommendation.reason}</p>
        </div>
      </Alert>
    )
  }

  const caution = recommendation.status === 'recommended_with_caution'
  const Icon = caution ? AlertTriangle : CheckCircle2
  return (
    <Alert tone={caution ? 'warning' : 'success'} role="status" aria-live="polite" className="flex gap-3">
      <Icon aria-hidden className="mt-0.5 size-5 shrink-0" />
      <div>
        <p className="font-semibold">
          {caution ? 'Recommended with caution' : 'Recommended'}: {route?.label ?? recommendation.route_id}
        </p>
        <p className="mt-1">{recommendation.reason}</p>
        {recommendation.cautions.length > 0 && (
          <ul className="mt-2 list-disc space-y-0.5 pl-5">
            {recommendation.cautions.map((caution) => (
              <li key={caution}>{caution}</li>
            ))}
          </ul>
        )}
      </div>
    </Alert>
  )
}

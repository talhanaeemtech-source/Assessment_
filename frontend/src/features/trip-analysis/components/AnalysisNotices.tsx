import { Info } from 'lucide-react'

import { Alert } from '@/components/ui/alert'

import type { TripAnalysis } from '../types'

/** Provider warnings, partial-forecast status and modelling limitations: never hidden. */
export function AnalysisNotices({ analysis }: { analysis: TripAnalysis }) {
  return (
    <div className="flex flex-col gap-2">
      {analysis.status === 'partial' && (
        <Alert tone="warning">
          <p className="font-semibold">Partial forecast</p>
          <p>
            Some weather data is unavailable. Affected segments are shown as Unknown risk, never as
            Low.
          </p>
        </Alert>
      )}
      {analysis.warnings.length > 0 && (
        <Alert tone="info">
          <p className="font-semibold">Notes from the analysis</p>
          <ul className="mt-1 list-disc space-y-0.5 pl-5">
            {analysis.warnings.map((warning) => (
              <li key={warning}>{warning}</li>
            ))}
          </ul>
        </Alert>
      )}
      <details className="rounded-md border border-slate-200 bg-white px-3 py-2 text-xs text-slate-600">
        <summary className="flex cursor-pointer items-center gap-1.5 font-medium text-slate-700">
          <Info aria-hidden className="size-3.5" /> How this analysis works
        </summary>
        <ul className="mt-2 list-disc space-y-1 pl-5">
          {analysis.limitations.map((limitation) => (
            <li key={limitation}>{limitation}</li>
          ))}
          <li>
            Routes with any No Travel segment are never recommended. Eligible routes are ranked by
            fewest Severe miles, then fewest High miles, then lowest average risk, then shortest time.
          </li>
        </ul>
      </details>
    </div>
  )
}

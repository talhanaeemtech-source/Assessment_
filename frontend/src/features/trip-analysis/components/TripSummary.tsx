import type { TripAnalysis } from '../types'
import { formatDateTime, formatWeight } from '../utils/format'

export function TripSummary({ analysis }: { analysis: TripAnalysis }) {
  const { input } = analysis
  return (
    <dl className="grid grid-cols-2 gap-x-4 gap-y-1 rounded-md bg-slate-100 px-3 py-2 text-xs">
      <dt className="text-slate-500">From</dt>
      <dd className="truncate text-right font-medium text-slate-800">{input.origin.label}</dd>
      <dt className="text-slate-500">To</dt>
      <dd className="truncate text-right font-medium text-slate-800">{input.destination.label}</dd>
      <dt className="text-slate-500">Departure</dt>
      <dd className="text-right font-medium text-slate-800">{formatDateTime(input.departure_time)}</dd>
      <dt className="text-slate-500">Load · checkpoints</dt>
      <dd className="text-right font-medium text-slate-800">
        {formatWeight(input.load_weight_lb)} · every {input.checkpoint_interval_miles} mi
      </dd>
    </dl>
  )
}

import { MapPin } from 'lucide-react'

import type { RouteAnalysis } from '../types'
import { formatShortDateTime } from '../utils/format'
import { checkpointTitle, countCheckpointLevels } from '../utils/map'
import { RISK_LABEL, RISK_LEVELS } from '../utils/risk'
import { RiskBadge } from './RiskBadge'

/** Missing values read "No data", never 0 (OD-3). */
function numberOrNoData(value: number | null, digits: number) {
  return value === null ? <span className="text-slate-500">No data</span> : value.toFixed(digits)
}

interface CheckpointTableProps {
  route: RouteAnalysis
  onShowOnMap: (checkpointIndex: number) => void
}

/** Keyboard- and screen-reader-accessible list of the same checkpoints drawn on the map. */
export function CheckpointTable({ route, onShowOnMap }: CheckpointTableProps) {
  const counts = countCheckpointLevels(route.checkpoints.map((cp) => cp.risk.overall))
  const breakdown = RISK_LEVELS.filter((level) => counts[level])
    .map((level) => `${counts[level]} ${RISK_LABEL[level]}`)
    .join(' · ')

  return (
    <details className="group rounded-lg border border-slate-200 bg-white shadow-sm">
      <summary className="cursor-pointer list-none rounded-lg p-3 text-sm focus-visible:ring-2 focus-visible:ring-slate-900 focus-visible:outline-none">
        <span className="font-semibold text-slate-900">Checkpoint details: {route.label}</span>
        <span className="ml-1 text-slate-500">({route.checkpoints.length})</span>
        <span className="float-right text-xs text-slate-500 group-open:hidden">Show</span>
        <span className="float-right hidden text-xs text-slate-500 group-open:inline">Hide</span>
        <span className="mt-0.5 block text-xs text-slate-600">{breakdown}</span>
      </summary>
      <div className="max-h-[28rem] overflow-auto border-t border-slate-200">
        <table className="w-full text-left text-xs">
          <caption className="sr-only">
            Checkpoints on {route.label}: distance, estimated arrival, forecast and risk
          </caption>
          <thead className="sticky top-0 bg-slate-50 text-slate-500">
            <tr>
              <th scope="col" className="py-2 pr-1 pl-3 font-medium">#</th>
              <th scope="col" className="px-1.5 py-2 font-medium">Mile</th>
              <th scope="col" className="px-1.5 py-2 font-medium">ETA</th>
              <th scope="col" className="px-1.5 py-2 font-medium">Wind <span className="font-normal">mph</span></th>
              <th scope="col" className="px-1.5 py-2 font-medium">Rain <span className="font-normal">in/h</span></th>
              <th scope="col" className="px-1.5 py-2 font-medium">Snow <span className="font-normal">in/h</span></th>
              <th scope="col" className="py-2 pr-3 pl-1.5 font-medium">Risk</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {route.checkpoints.map((cp) => (
              <tr key={cp.index} className="whitespace-nowrap">
                <td className="py-1.5 pr-1 pl-3">
                  <button
                    type="button"
                    onClick={() => onShowOnMap(cp.index)}
                    className="inline-flex items-center gap-1 rounded text-slate-800 underline-offset-2 hover:underline focus-visible:ring-2 focus-visible:ring-slate-900 focus-visible:outline-none"
                    aria-label={`Show ${cp.is_origin ? 'Start' : cp.is_destination ? 'End' : checkpointTitle(cp)} on the map`}
                  >
                    <MapPin aria-hidden className="size-3 text-slate-400" />
                    {cp.is_origin ? 'Start' : cp.is_destination ? 'End' : cp.index}
                  </button>
                </td>
                <td className="px-1.5 py-1.5 tabular-nums">{cp.distance_miles.toFixed(0)}</td>
                <td className="px-1.5 py-1.5">{formatShortDateTime(cp.eta)}</td>
                <td className="px-1.5 py-1.5 tabular-nums">{numberOrNoData(cp.weather.wind_mph, 0)}</td>
                <td className="px-1.5 py-1.5 tabular-nums">{numberOrNoData(cp.weather.rain_in_per_hr, 2)}</td>
                <td className="px-1.5 py-1.5 tabular-nums">{numberOrNoData(cp.weather.snow_in_per_hr, 2)}</td>
                <td className="py-1.5 pr-3 pl-1.5">
                  <RiskBadge level={cp.risk.overall} />
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </details>
  )
}

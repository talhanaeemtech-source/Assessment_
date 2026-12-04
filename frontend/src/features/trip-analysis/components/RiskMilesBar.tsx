import type { RiskLevel, RouteAnalysis } from '../types'
import { formatMiles } from '../utils/format'
import { RISK_COLOR, RISK_LABEL, RISK_LEVELS } from '../utils/risk'

/** Stacked bar of miles per risk level, with a text breakdown (no colour-only meaning). */
export function RiskMilesBar({ summary }: { summary: RouteAnalysis['summary'] }) {
  const entries = RISK_LEVELS.map((level) => [level, summary.miles_by_level[level] ?? 0] as const)
  const total = entries.reduce((sum, [, miles]) => sum + miles, 0)
  const present = entries.filter(([, miles]) => miles > 0)

  return (
    <div>
      <div className="flex h-2.5 w-full overflow-hidden rounded-full bg-slate-100" aria-hidden>
        {total > 0 &&
          present.map(([level, miles]) => (
            <div
              key={level}
              style={{ width: `${(miles / total) * 100}%`, backgroundColor: RISK_COLOR[level] }}
            />
          ))}
      </div>
      <dl className="mt-2 grid grid-cols-2 gap-x-4 gap-y-1 text-xs sm:grid-cols-3">
        {present.map(([level, miles]) => (
          <MilesItem key={level} level={level} miles={miles} />
        ))}
      </dl>
    </div>
  )
}

function MilesItem({ level, miles }: { level: RiskLevel; miles: number }) {
  return (
    <div className="flex items-center gap-1.5">
      <span aria-hidden className="size-2 rounded-full" style={{ backgroundColor: RISK_COLOR[level] }} />
      <dt className="text-slate-600">{RISK_LABEL[level]}</dt>
      <dd className="ml-auto font-medium tabular-nums text-slate-900">{formatMiles(miles)}</dd>
    </div>
  )
}

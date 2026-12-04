import { cn } from '@/lib/utils'

import type { RiskLevel } from '../types'
import { RISK_BADGE_CLASS, RISK_COLOR, RISK_LABEL } from '../utils/risk'

/** Colour plus text label: risk is never conveyed by colour alone. */
export function RiskBadge({ level, className }: { level: RiskLevel; className?: string }) {
  return (
    <span
      className={cn(
        'inline-flex items-center gap-1.5 rounded-full px-2 py-0.5 text-xs font-medium ring-1 ring-inset',
        RISK_BADGE_CLASS[level],
        className,
      )}
    >
      <span aria-hidden className="size-2 rounded-full" style={{ backgroundColor: RISK_COLOR[level] }} />
      {RISK_LABEL[level]}
    </span>
  )
}

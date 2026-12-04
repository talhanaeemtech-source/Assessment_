import type { RiskLevel } from '../types'
import { checkpointMarkerStyle, heatmapAreaStyle } from '../utils/map'
import { RISK_LABEL, RISK_LEVELS } from '../utils/risk'

function MarkerSwatch({ level }: { level: RiskLevel }) {
  const s = checkpointMarkerStyle(level)
  const size = 22
  return (
    <svg aria-hidden width={size} height={size} viewBox={`0 0 ${size} ${size}`} className="shrink-0">
      <circle
        cx={size / 2}
        cy={size / 2}
        r={s.radius}
        fill={s.fillColor}
        stroke={s.color === '#ffffff' ? '#cbd5e1' : s.color}
        strokeWidth={s.weight}
        strokeDasharray={s.dashArray}
      />
    </svg>
  )
}

function AreaSwatch({ level }: { level: RiskLevel }) {
  const s = heatmapAreaStyle(level)
  return (
    <svg aria-hidden width={16} height={16} viewBox="0 0 16 16" className="shrink-0">
      <circle
        cx={8}
        cy={8}
        r={7}
        fill={s.fillColor}
        fillOpacity={Math.max(s.fillOpacity, 0.3)}
        stroke={s.color}
        strokeWidth={s.weight || 0}
        strokeDasharray={s.dashArray}
      />
    </svg>
  )
}

/** Legend for both layers. Each level has a text label; Unknown is explicitly "no data". */
export function RiskLegend({ showHeatmap }: { showHeatmap: boolean }) {
  return (
    <div aria-label="Map legend" role="group" className="text-xs text-slate-700">
      <ul className="grid grid-cols-2 gap-x-3 gap-y-1 sm:grid-cols-3">
        {RISK_LEVELS.map((level) => (
          <li key={level} className="flex items-center gap-1.5">
            <MarkerSwatch level={level} />
            {showHeatmap && <AreaSwatch level={level} />}
            <span>{level === 'unknown' ? 'Unknown (no data, not safe)' : RISK_LABEL[level]}</span>
          </li>
        ))}
      </ul>
      <p className="mt-1.5 text-[11px] text-slate-500">
        Circles on the selected route are checkpoints, rated for the forecast at their ETA.
        {showHeatmap && ' Soft shaded areas are the corridor heatmap for the hour on the slider.'}
      </p>
    </div>
  )
}

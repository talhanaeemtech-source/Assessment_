import { useId } from 'react'

import { formatDateTime } from '../utils/format'

interface ForecastSliderProps {
  maxHours: number
  startTime: string | null
  value: number
  onChange: (hour: number) => void
  disabled?: boolean
}

function hourLabel(hour: number, startTime: string | null): string {
  const offset = hour === 0 ? 'Departure' : `Departure + ${hour} h`
  if (!startTime) return offset
  return `${offset} · ${formatDateTime(new Date(Date.parse(startTime) + hour * 3_600_000).toISOString())}`
}

/** 0–48 h after departure (OD-5). Changing it filters data already loaded; no request is made. */
export function ForecastSlider({ maxHours, startTime, value, onChange, disabled }: ForecastSliderProps) {
  const id = useId()
  const label = hourLabel(value, startTime)
  const ticks = [0, 12, 24, 36, 48].filter((t) => t <= maxHours)
  return (
    <div className="flex flex-col gap-1">
      <div className="flex flex-wrap items-baseline justify-between gap-x-3">
        <label htmlFor={id} className="text-sm font-medium text-slate-800">
          Heatmap forecast hour
        </label>
        <output htmlFor={id} aria-live="polite" className="text-xs font-medium text-slate-700">
          {label}
        </output>
      </div>
      <input
        id={id}
        type="range"
        min={0}
        max={maxHours}
        step={1}
        value={value}
        disabled={disabled}
        aria-valuetext={label}
        onChange={(event) => onChange(Number(event.target.value))}
        className="w-full accent-slate-900 disabled:opacity-50"
      />
      <div aria-hidden className="flex justify-between text-[11px] text-slate-500">
        {ticks.map((t) => (
          <span key={t}>{t} h</span>
        ))}
      </div>
    </div>
  )
}

import type { Checkpoint, RiskLevel } from '../types'
import { formatDateTime, formatMiles, formatMph, formatRate, formatTemperature } from '../utils/format'
import { checkpointTitle } from '../utils/map'
import { RISK_LABEL } from '../utils/risk'
import { RiskBadge } from './RiskBadge'

const HAZARD_LABEL = { wind: 'wind', rain: 'rain', snow: 'snow' } as const

interface CheckpointDetailsProps {
  checkpoint: Checkpoint
  routeLabel: string
  routeMiles: number
}

/** Everything the backend reported for one checkpoint. Used in the map popup. */
export function CheckpointDetails({ checkpoint, routeLabel, routeMiles }: CheckpointDetailsProps) {
  const { weather, risk } = checkpoint
  const rows: { name: string; value: string; level: RiskLevel; note?: string }[] = [
    {
      name: 'Wind',
      value: `${formatMph(weather.wind_mph)}${weather.gust_mph === null ? '' : ` (gusts ${formatMph(weather.gust_mph)})`}`,
      level: risk.wind,
      note: risk.load_rule_applied
        ? `${risk.load_rule_applied}: ${RISK_LABEL[risk.wind_before_load_rules]} → ${RISK_LABEL[risk.wind]} for this load`
        : undefined,
    },
    { name: 'Rain', value: formatRate(weather.rain_in_per_hr), level: risk.rain },
    { name: 'Snow', value: formatRate(weather.snow_in_per_hr), level: risk.snow },
  ]

  return (
    <div className="min-w-56 text-xs text-slate-700">
      <div className="flex items-center justify-between gap-3">
        <p className="text-sm font-semibold text-slate-900">{checkpointTitle(checkpoint)}</p>
        <RiskBadge level={risk.overall} />
      </div>
      <p className="mt-0.5 text-slate-500">
        {routeLabel} · mile {formatMiles(checkpoint.distance_miles).replace(' mi', '')} of {formatMiles(routeMiles)}
      </p>
      <dl className="mt-2 grid grid-cols-[auto_1fr] gap-x-3 gap-y-0.5">
        <dt className="text-slate-500">ETA</dt>
        <dd>{formatDateTime(checkpoint.eta)}</dd>
        <dt className="text-slate-500">Forecast hour</dt>
        <dd>{formatDateTime(checkpoint.forecast_time)}</dd>
        <dt className="text-slate-500">Temperature</dt>
        <dd>{formatTemperature(weather.temperature_f)}</dd>
      </dl>
      <table className="mt-2 w-full">
        <caption className="sr-only">Weather and risk by hazard</caption>
        <tbody>
          {rows.map((row) => (
            <tr key={row.name} className="align-top">
              <th scope="row" className="py-0.5 pr-2 text-left font-normal text-slate-500">
                {row.name}
              </th>
              <td className="py-0.5 pr-2">
                {row.value}
                {row.note && <span className="block text-[11px] text-slate-500">{row.note}</span>}
              </td>
              <td className="py-0.5 text-right">
                <RiskBadge level={row.level} />
              </td>
            </tr>
          ))}
        </tbody>
      </table>
      {risk.driving_hazard && (
        <p className="mt-1.5">
          Overall {RISK_LABEL[risk.overall]}, driven by {HAZARD_LABEL[risk.driving_hazard]}.
        </p>
      )}
      {!risk.data_complete && (
        <p className="mt-1.5 rounded bg-slate-100 px-1.5 py-1 text-slate-700">
          Forecast data incomplete at this checkpoint. Missing values are treated as Unknown, not safe.
        </p>
      )}
    </div>
  )
}

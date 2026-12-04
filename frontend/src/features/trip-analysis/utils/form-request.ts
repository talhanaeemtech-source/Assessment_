import type { TripFormValues } from '../schemas/trip-form'
import type { AnalyzeTripRequest } from '../types'
import { localInputToIsoWithOffset } from './datetime'

/** Backend field name → form field name, for showing server-side validation errors inline. */
export const SERVER_FIELD_MAP = {
  origin: 'origin',
  destination: 'destination',
  departure_time: 'departureLocal',
  load_weight_lb: 'loadWeightLb',
  checkpoint_interval_miles: 'intervalMiles',
} as const satisfies Record<string, keyof TripFormValues>

export type ServerFieldErrors = Partial<Record<keyof typeof SERVER_FIELD_MAP, string>>

export function toAnalyzeRequest(values: TripFormValues): AnalyzeTripRequest {
  if (!values.origin || !values.destination) throw new Error('Form submitted without places')
  return {
    origin: { lat: values.origin.lat, lon: values.origin.lon, label: values.origin.label },
    destination: {
      lat: values.destination.lat,
      lon: values.destination.lon,
      label: values.destination.label,
    },
    departure_time: localInputToIsoWithOffset(values.departureLocal),
    load_weight_lb: values.loadWeightLb,
    checkpoint_interval_miles: Number(values.intervalMiles),
  }
}


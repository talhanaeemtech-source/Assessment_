import { z } from 'zod'

import { placeSchema } from './analysis'

/** Client-side mirrors of backend rules (docs/API.md), for immediate feedback only.
 * The backend re-validates everything and its field errors are shown as well. */
export const CHECKPOINT_INTERVALS = ['10', '25', '50'] as const
export const DEFAULT_INTERVAL = '25'
export const MAX_LOAD_WEIGHT_LB = 200_000
const PAST_TOLERANCE_MS = 60 * 60 * 1000
const MAX_AHEAD_MS = 7 * 24 * 60 * 60 * 1000

export function createTripFormSchema(now: () => Date = () => new Date()) {
  return z
    .object({
      origin: placeSchema.nullable(),
      destination: placeSchema.nullable(),
      departureLocal: z.string().min(1, 'Choose a departure date and time.'),
      loadWeightLb: z
        .number({ error: 'Enter the load weight in pounds.' })
        .gt(0, 'Load weight must be greater than 0 lb.')
        .max(MAX_LOAD_WEIGHT_LB, 'Load weight cannot exceed 200,000 lb.'),
      intervalMiles: z.enum(CHECKPOINT_INTERVALS),
    })
    .superRefine((values, ctx) => {
      if (!values.origin) {
        ctx.addIssue({ code: 'custom', path: ['origin'], message: 'Select an origin from the list.' })
      }
      if (!values.destination) {
        ctx.addIssue({
          code: 'custom',
          path: ['destination'],
          message: 'Select a destination from the list.',
        })
      }
      if (
        values.origin &&
        values.destination &&
        values.origin.lat === values.destination.lat &&
        values.origin.lon === values.destination.lon
      ) {
        ctx.addIssue({
          code: 'custom',
          path: ['destination'],
          message: 'Destination must be different from the origin.',
        })
      }
      const departure = new Date(values.departureLocal)
      if (values.departureLocal && Number.isNaN(departure.getTime())) {
        ctx.addIssue({ code: 'custom', path: ['departureLocal'], message: 'Enter a valid date and time.' })
      } else if (values.departureLocal) {
        const current = now().getTime()
        if (departure.getTime() < current - PAST_TOLERANCE_MS) {
          ctx.addIssue({ code: 'custom', path: ['departureLocal'], message: 'Departure cannot be in the past.' })
        } else if (departure.getTime() > current + MAX_AHEAD_MS) {
          ctx.addIssue({
            code: 'custom',
            path: ['departureLocal'],
            message: 'Departure must be within 7 days (forecast limit).',
          })
        }
      }
    })
}

export type TripFormValues = z.infer<ReturnType<typeof createTripFormSchema>>

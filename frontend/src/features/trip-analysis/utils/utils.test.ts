import { ApiError } from '@/lib/api-client'

import { analysisSchema } from '../schemas/analysis'
import { createTripFormSchema } from '../schemas/trip-form'
import { makeAnalysis } from '../test/fixtures'
import { localInputToIsoWithOffset, nextFullHourLocal } from './datetime'
import { describeError, serverFieldErrors } from './errors'
import { formatDuration, formatMiles } from './format'
import { toAnalyzeRequest } from './form-request'

describe('datetime (TZ=America/Chicago)', () => {
  it('adds the explicit local offset, including DST', () => {
    expect(localInputToIsoWithOffset('2026-12-06T08:00')).toBe('2026-12-06T08:00:00-06:00')
    expect(localInputToIsoWithOffset('2026-07-06T08:00')).toBe('2026-07-06T08:00:00-05:00')
  })

  it('defaults to the next full hour', () => {
    expect(nextFullHourLocal(new Date(2026, 11, 6, 9, 41))).toBe('2026-12-06T10:00')
    expect(nextFullHourLocal(new Date(2026, 11, 6, 23, 5))).toBe('2026-12-07T00:00')
  })
})

describe('format', () => {
  it('formats miles and durations', () => {
    expect(formatMiles(1000.85)).toBe('1,000.9 mi')
    expect(formatDuration(19.121)).toBe('19 h 07 min')
    expect(formatDuration(0.5)).toBe('30 min')
  })
})

describe('response schema', () => {
  it('accepts the documented contract', () => {
    expect(analysisSchema.safeParse(makeAnalysis()).success).toBe(true)
  })

  it('rejects unexpected risk levels and versions', () => {
    const bad = makeAnalysis()
    expect(analysisSchema.safeParse({ ...bad, api_version: 'v2' }).success).toBe(false)
    const route = { ...bad.routes[0]!, summary: { ...bad.routes[0]!.summary, max_level: 'extreme' } }
    expect(analysisSchema.safeParse({ ...bad, routes: [route] }).success).toBe(false)
  })
})

describe('trip form schema', () => {
  const now = new Date('2026-12-06T12:00:00-06:00')
  const schema = createTripFormSchema(() => now)
  const place = { label: 'A', lat: 41.8, lon: -87.6 }
  const valid = {
    origin: place,
    destination: { label: 'B', lat: 39.7, lon: -104.9 },
    departureLocal: '2026-12-06T14:00',
    loadWeightLb: 40000,
    intervalMiles: '25' as const,
  }
  const issues = (values: object) =>
    schema.safeParse(values).error?.issues.map((i) => `${i.path.join('.')}: ${i.message}`) ?? []

  it('accepts valid input', () => {
    expect(issues(valid)).toEqual([])
  })

  it.each([
    [{ origin: null }, 'origin: Select an origin from the list.'],
    [{ destination: place }, 'destination: Destination must be different from the origin.'],
    [{ departureLocal: '2026-12-06T09:00' }, 'departureLocal: Departure cannot be in the past.'],
    [{ departureLocal: '2026-12-14T09:00' }, 'departureLocal: Departure must be within 7 days (forecast limit).'],
    [{ loadWeightLb: 0 }, 'loadWeightLb: Load weight must be greater than 0 lb.'],
    [{ loadWeightLb: 250000 }, 'loadWeightLb: Load weight cannot exceed 200,000 lb.'],
    [{ loadWeightLb: Number.NaN }, 'loadWeightLb: Enter the load weight in pounds.'],
  ])('rejects %o', (override, expected) => {
    expect(issues({ ...valid, ...override })).toContain(expected)
  })

  it('builds the API request with explicit timezone and numeric interval', () => {
    expect(toAnalyzeRequest(valid)).toEqual({
      origin: { lat: 41.8, lon: -87.6, label: 'A' },
      destination: { lat: 39.7, lon: -104.9, label: 'B' },
      departure_time: '2026-12-06T14:00:00-06:00',
      load_weight_lb: 40000,
      checkpoint_interval_miles: 25,
    })
  })
})

describe('error mapping', () => {
  it('maps backend field errors (including nested) to form fields', () => {
    const error = new ApiError({
      kind: 'http',
      status: 400,
      code: 'validation_error',
      message: 'Invalid',
      details: {
        fields: {
          departure_time: ['Include a timezone offset.'],
          origin: { lat: ['Ensure this value is less than or equal to 90.'] },
          non_field_errors: ['Destination must be different from the origin.'],
        },
      },
    })
    expect(serverFieldErrors(error)).toEqual({
      departure_time: 'Include a timezone offset.',
      origin: 'Ensure this value is less than or equal to 90.',
      destination: 'Destination must be different from the origin.',
    })
  })

  it('gives friendly messages and keeps the request id', () => {
    const error = new ApiError({ kind: 'http', status: 503, code: 'provider_rate_limited', message: 'x', requestId: 'r-1' })
    expect(describeError(error)).toEqual({
      title: 'Analysis failed',
      message: 'A data provider is busy (rate limit reached). Please retry in a minute.',
      requestId: 'r-1',
    })
    expect(serverFieldErrors(error)).toBeUndefined()
  })
})

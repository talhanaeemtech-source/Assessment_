import { readFileSync } from 'node:fs'

import { test as base, expect, type Page } from '@playwright/test'

/**
 * Test data: real `POST /api/v1/trips/analyze/` responses recorded from the local backend
 * (ORS + Open-Meteo, 2026-12-05). Scenarios the live weather did not produce (no safe route,
 * missing forecasts) are derived from a recorded response the same way the backend would
 * shape them. Used only by tests; the app never ships mock data.
 */

// The app's own response type, so fixtures stay in step with the API contract.
export type Analysis = import('../src/features/trip-analysis/types').TripAnalysis
type Route = Analysis['routes'][number]

function load(name: string): Analysis {
  return JSON.parse(readFileSync(new URL(`./fixtures/${name}.json`, import.meta.url), 'utf8')) as Analysis
}

export const threeRoutes = (): Analysis => load('chicago-denver')
export const twoRoutes = (): Analysis => load('dallas-atlanta')
export const oneRoute = (): Analysis => load('la-phoenix')

function setCheckpointLevel(route: Route, index: number, level: Route['checkpoints'][number]['risk']['overall']) {
  const cp = route.checkpoints[index]
  if (!cp) throw new Error(`no checkpoint ${index}`)
  cp.risk.overall = level
  cp.risk.wind = level
  cp.risk.driving_hazard = level === 'unknown' ? null : 'wind'
}

/** Every route crosses No Travel wind, so none is eligible (OD-2). */
export function noSafeRoute(): Analysis {
  const a = threeRoutes()
  for (const route of a.routes) {
    setCheckpointLevel(route, 4, 'no_travel')
    route.is_eligible = false
    route.summary.has_no_travel = true
    route.summary.max_level = 'no_travel'
    route.summary.miles_by_level.no_travel = 25
    route.summary.miles_by_level.low = (route.summary.miles_by_level.low ?? 0) - 25
  }
  a.recommendation = {
    status: 'no_safe_route',
    route_id: null,
    deciding_criterion: null,
    reason:
      'No safe route is available: every route crosses No Travel conditions. Consider delaying departure. ' +
      'Excluded because of No Travel conditions: Route 1 (25.0 No Travel mi), Route 3 (25.0 No Travel mi), Route 2 (25.0 No Travel mi).',
    cautions: [],
    ranked_route_ids: a.recommendation.ranked_route_ids,
    ineligible_route_ids: a.recommendation.ranked_route_ids,
  }
  return a
}

/** Two checkpoints on the recommended route have no forecast: Unknown, never Low (OD-3). */
export function incompleteWeather(): Analysis {
  const a = threeRoutes()
  const route = a.routes.find((r) => r.id === a.recommendation.route_id)
  if (!route) throw new Error('fixture has no recommended route')
  for (const index of [6, 7]) {
    setCheckpointLevel(route, index, 'unknown')
    const cp = route.checkpoints[index]!
    cp.risk.wind = 'unknown'
    cp.risk.rain = 'unknown'
    cp.risk.snow = 'unknown'
    cp.risk.data_complete = false
    cp.weather = { wind_mph: null, gust_mph: null, rain_in_per_hr: null, snow_in_per_hr: null, temperature_f: null }
  }
  route.summary.unknown_miles = 50
  route.summary.miles_by_level.unknown = 50
  route.summary.miles_by_level.low = (route.summary.miles_by_level.low ?? 0) - 50
  route.summary.incomplete_checkpoint_count = 2
  a.status = 'partial'
  a.warnings = [
    `Forecast data is missing for 2 checkpoint(s) on ${route.label}; their risk is shown as Unknown, not Low.`,
  ]
  a.recommendation.status = 'recommended_with_caution'
  a.recommendation.cautions = ['Forecast coverage is incomplete: risk is Unknown for 50.0 mi.']
  return a
}

/**
 * Heatmap that changes with the hour: every 4th point is Severe for hours 0–11 and has no
 * data (null) for hours 40–48; everything else keeps its recorded level.
 */
export function changingHeatmap(): Analysis & { expected: { severeAtStart: number; unknownAtEnd: number } } {
  const a = threeRoutes()
  let marked = 0
  a.heatmap.points.forEach((point, i) => {
    if (i % 4 !== 0) {
      point.levels = point.levels.map(() => 0)
      return
    }
    marked++
    point.levels = point.levels.map((_, h) => (h < 12 ? 3 : h >= 40 ? null : 0))
  })
  return Object.assign(a, { expected: { severeAtStart: marked, unknownAtEnd: marked } })
}

const PLACES: Record<string, { label: string; lat: number; lon: number }> = {
  chi: { label: 'Chicago, IL, USA', lat: 41.8781, lon: -87.6298 },
  den: { label: 'Denver, CO, USA', lat: 39.7392, lon: -104.9903 },
}

// 1×1 transparent PNG so map tiles never hit the network in tests.
const BLANK_TILE = Buffer.from(
  'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNkYAAAAAYAAjCB0C8AAAAASUVORK5CYII=',
  'base64',
)

export interface MockedApi {
  analyzeRequests: () => number
  lastBody: () => Record<string, unknown> | undefined
}

export async function mockApi(page: Page, analysis: Analysis): Promise<MockedApi> {
  let count = 0
  let body: Record<string, unknown> | undefined
  await page.route('https://tile.openstreetmap.org/**', (route) =>
    route.fulfill({ status: 200, contentType: 'image/png', body: BLANK_TILE }),
  )
  await page.route('**/api/v1/health/', (route) => route.fulfill({ json: { status: 'ok', api_version: 'v1' } }))
  await page.route('**/api/v1/geocoding/search/**', (route) => {
    const q = new URL(route.request().url()).searchParams.get('q')?.toLowerCase() ?? ''
    const place = PLACES[q.slice(0, 3)]
    return route.fulfill({ json: { results: place ? [place] : [] } })
  })
  await page.route('**/api/v1/trips/analyze/', (route) => {
    count++
    body = route.request().postDataJSON() as Record<string, unknown>
    return route.fulfill({ json: analysis })
  })
  return { analyzeRequests: () => count, lastBody: () => body }
}

/** Fills the form, submits, and waits for results and the lazy-loaded map. */
export async function analyzeTrip(page: Page) {
  await page.goto('/')
  for (const [name, text, option] of [
    [/origin/i, 'Chicago', 'Chicago, IL, USA'],
    [/destination/i, 'Denver', 'Denver, CO, USA'],
  ] as const) {
    await page.getByRole('combobox', { name }).fill(text)
    await page.getByRole('option', { name: option }).click()
  }
  await page.getByRole('button', { name: /analyze routes/i }).click()
  await expect(page.getByRole('region', { name: 'Analysis results' })).toBeVisible()
  // Map is lazy-loaded; wait until route lines are drawn.
  await expect(page.locator('path.route-line').first()).toBeAttached()
}

/** Screen point on an SVG path where that exact element receives the click/tap. */
export async function pointOn(page: Page, selector: string): Promise<{ x: number; y: number }> {
  const point = await page.evaluate((sel) => {
    const el = document.querySelector(sel)
    if (!(el instanceof SVGGeometryElement)) return null
    const ctm = el.getScreenCTM()
    if (!ctm) return null
    const len = el.getTotalLength()
    for (let f = 0.02; f < 1; f += 0.02) {
      const p = el.getPointAtLength(len * f)
      const x = p.x * ctm.a + ctm.e
      const y = p.y * ctm.d + ctm.f
      if (document.elementFromPoint(x, y) === el) return { x, y }
    }
    return null
  }, selector)
  if (!point) throw new Error(`no clickable point on ${selector}`)
  return point
}

/** Fails the test on any console error or uncaught exception. */
export const test = base.extend<{ consoleErrors: string[] }>({
  consoleErrors: [
    async ({ page }, use) => {
      const errors: string[] = []
      page.on('console', (m) => {
        if (m.type() === 'error') errors.push(m.text())
      })
      page.on('pageerror', (e) => errors.push(e.message))
      await use(errors)
      expect(errors, 'console errors').toEqual([])
    },
    { auto: true },
  ],
})

export { expect }

import {
  analyzeTrip,
  changingHeatmap,
  expect,
  incompleteWeather,
  mockApi,
  noSafeRoute,
  oneRoute,
  pointOn,
  test,
  threeRoutes,
  twoRoutes,
} from './fixtures.ts'

const SEVERE = '#dc2626'
const UNKNOWN = '#64748b'

function card(page: import('@playwright/test').Page, label: string) {
  return page.getByRole('article', { name: new RegExp(`^${label}, rank`) })
}

test.describe('trip analysis journey', () => {
  test('submits a validated trip and shows recommendation, ranked cards and the map', async ({ page }) => {
    const data = threeRoutes()
    const api = await mockApi(page, data)
    await analyzeTrip(page)

    expect(api.lastBody()).toMatchObject({
      origin: { label: 'Chicago, IL, USA' },
      destination: { label: 'Denver, CO, USA' },
      load_weight_lb: 40000,
      checkpoint_interval_miles: 25,
    })
    expect(String(api.lastBody()?.departure_time)).toMatch(/[+-]\d{2}:\d{2}$/)

    await expect(page.getByText('Recommended: Route 1', { exact: true })).toBeVisible()
    await expect(page.getByText(data.recommendation.reason)).toBeVisible()
    const labels = await page.getByRole('article').evaluateAll((els) => els.map((e) => e.getAttribute('aria-label')))
    expect(labels).toEqual(['Route 1, rank 1', 'Route 3, rank 2', 'Route 2, rank 3'])

    // Every backend route is drawn, nothing more.
    await expect(page.locator('path.route-line')).toHaveCount(3)
    const recommended = data.routes.find((r) => r.id === 'route-1')!
    await expect(page.locator('path.checkpoint-marker')).toHaveCount(recommended.checkpoints.length)
    await expect(page.locator('.leaflet-tooltip', { hasText: 'Recommended: Route 1' })).toBeVisible()
    expect(api.analyzeRequests()).toBe(1)
  })

  test('route card selection highlights the route on the map', async ({ page }) => {
    const data = threeRoutes()
    await mockApi(page, data)
    await analyzeTrip(page)

    await expect(page.locator('path.route-line-route-1')).toHaveAttribute('stroke-width', '6')
    await card(page, 'Route 3').getByRole('button').click()

    await expect(card(page, 'Route 3').getByRole('button')).toHaveAttribute('aria-pressed', 'true')
    await expect(page.locator('path.route-line-route-3')).toHaveAttribute('stroke-width', '6')
    await expect(page.locator('path.route-line-route-1')).toHaveAttribute('stroke-width', '4')
    const route3 = data.routes.find((r) => r.id === 'route-3')!
    await expect(page.locator('path.checkpoint-marker')).toHaveCount(route3.checkpoints.length)
    await expect(page.getByText('Checkpoint details: Route 3')).toBeVisible()
    await expect(page.getByRole('status').filter({ hasText: 'Map showing Route 3' })).toBeAttached()
  })

  test('clicking or tapping a route on the map selects its card', async ({ page, isMobile }) => {
    await mockApi(page, threeRoutes())
    await analyzeTrip(page)
    await page.locator('.leaflet-container').scrollIntoViewIfNeeded()

    const { x, y } = await pointOn(page, 'path.route-hit-route-2')
    if (isMobile) await page.touchscreen.tap(x, y)
    else await page.mouse.click(x, y)

    await expect(card(page, 'Route 2').getByRole('button')).toHaveAttribute('aria-pressed', 'true')
    await expect(card(page, 'Route 1').getByRole('button')).toHaveAttribute('aria-pressed', 'false')
    await expect(page.locator('path.route-line-route-2')).toHaveAttribute('stroke-width', '6')
  })

  test('checkpoint table shows details and opens the matching map popup', async ({ page }) => {
    const data = threeRoutes()
    await mockApi(page, data)
    await analyzeTrip(page)
    const cp = data.routes.find((r) => r.id === 'route-1')!.checkpoints[5]!

    await page.getByText('Checkpoint details: Route 1').click()
    const table = page.getByRole('table', { name: /Checkpoints on Route 1/ })
    await expect(table.getByRole('row')).toHaveCount(data.routes[0]!.checkpoints.length + 1)
    await table.getByRole('button', { name: 'Show Checkpoint 5 on the map' }).click()

    const popup = page.locator('.leaflet-popup-content')
    await expect(popup).toBeVisible()
    await expect(popup).toContainText('Checkpoint 5')
    await expect(popup).toContainText(`mile ${cp.distance_miles}`)
    await expect(popup).toContainText('ETA')
    await expect(popup).toContainText(`${Math.round(cp.weather.wind_mph!)} mph`)
    await expect(popup.getByRole('table', { name: 'Weather and risk by hazard' })).toBeVisible()
    await expect(page.getByRole('status').filter({ hasText: 'Map showing Checkpoint 5 on Route 1' })).toBeAttached()

    await page.locator('.leaflet-popup-close-button').click()
    await expect(popup).toBeHidden()
  })

  test('heatmap slider changes the displayed forecast hour without new requests', async ({ page }) => {
    const data = changingHeatmap()
    const api = await mockApi(page, data)
    await analyzeTrip(page)
    const cells = page.locator('.leaflet-heatmap-pane path')
    await expect(cells).toHaveCount(data.heatmap.points.length)
    const severe = cells.and(page.locator(`[fill="${SEVERE}"]`))
    const unknown = cells.and(page.locator(`[fill="${UNKNOWN}"][stroke-dasharray="4 4"]`))
    const slider = page.getByRole('slider', { name: /heatmap forecast hour/i })

    await expect(slider).toHaveAttribute('aria-valuetext', /^Departure · /)
    await expect(severe).toHaveCount(data.expected.severeAtStart)
    await expect(unknown).toHaveCount(0)

    await slider.fill('20')
    await expect(slider).toHaveAttribute('aria-valuetext', /^Departure \+ 20 h · /)
    await expect(severe).toHaveCount(0)

    await slider.fill('45')
    await expect(unknown).toHaveCount(data.expected.unknownAtEnd)

    await slider.fill('48')
    await expect(slider).toHaveAttribute('aria-valuetext', /^Departure \+ 48 h · /)
    expect(api.analyzeRequests()).toBe(1)

    await page.getByRole('checkbox', { name: 'Weather heatmap' }).uncheck()
    await expect(cells).toHaveCount(0)
    await expect(slider).toBeHidden()
    expect(api.analyzeRequests()).toBe(1)
  })
})

test.describe('scenarios', () => {
  test('one route: shows the honest count and the single-route reason', async ({ page }) => {
    await mockApi(page, oneRoute())
    await analyzeTrip(page)
    await expect(page.getByText('1 distinct route found (3 requested)')).toBeVisible()
    await expect(page.getByText(/only distinct route available/).first()).toBeVisible()
    await expect(page.getByRole('article')).toHaveCount(1)
    await expect(page.locator('path.route-line')).toHaveCount(1)
  })

  test('two routes: both drawn and ranked', async ({ page }) => {
    const data = twoRoutes()
    await mockApi(page, data)
    await analyzeTrip(page)
    await expect(page.getByText('2 distinct routes found (3 requested)')).toBeVisible()
    await expect(page.getByRole('article')).toHaveCount(2)
    await expect(page.locator('path.route-line')).toHaveCount(2)
    await expect(page.getByText(data.recommendation.reason)).toBeVisible()
  })

  test('no safe route: no recommendation, every route marked ineligible, No Travel visible', async ({ page }) => {
    await mockApi(page, noSafeRoute())
    await analyzeTrip(page)
    await expect(page.getByText('No safe route available')).toBeVisible()
    await expect(page.getByText(/every route crosses No Travel conditions/)).toBeVisible()
    await expect(page.getByText('Not eligible: No Travel conditions')).toHaveCount(3)
    await expect(page.getByText('Recommended', { exact: true })).toHaveCount(0)
    await expect(page.locator('.leaflet-tooltip', { hasText: 'Recommended' })).toHaveCount(0)
    // Routes and segments are still shown.
    await expect(page.locator('path.route-line')).toHaveCount(3)
    await expect(page.locator('path.checkpoint-level-no_travel')).toHaveCount(1)
  })

  test('incomplete weather: Unknown is visible as missing data, never as Low', async ({ page }) => {
    await mockApi(page, incompleteWeather())
    await analyzeTrip(page)
    await expect(page.getByText('Recommended with caution: Route 1')).toBeVisible()
    await expect(page.getByText('Forecast coverage is incomplete: risk is Unknown for 50.0 mi.')).toBeVisible()
    await expect(page.getByText('Partial forecast')).toBeVisible()
    await expect(page.getByText(/Forecast data is missing for 2 checkpoint\(s\) on Route 1/)).toBeVisible()
    await expect(card(page, 'Route 1')).toContainText('Forecast incomplete: 2 of')

    const unknownMarkers = page.locator('path.checkpoint-level-unknown')
    await expect(unknownMarkers).toHaveCount(2)
    await expect(unknownMarkers.first()).toHaveAttribute('stroke-dasharray', '3 2')
    await expect(unknownMarkers.first()).toHaveAttribute('fill', '#ffffff')

    await page.getByText('Checkpoint details: Route 1').click()
    await expect(page.getByText(/1 Unknown|2 Unknown/)).toBeVisible()
    await page.getByRole('button', { name: 'Show Checkpoint 6 on the map' }).click()
    const popup = page.locator('.leaflet-popup-content')
    await expect(popup).toContainText('No data')
    await expect(popup).toContainText('Forecast data incomplete at this checkpoint')
  })
})

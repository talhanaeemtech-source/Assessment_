import { analyzeTrip, expect, mockApi, test, threeRoutes } from './fixtures.ts'

type Box = { x: number; y: number; width: number; height: number }
function intersects(a: Box, b: Box) {
  return a.x < b.x + b.width && a.x + a.width > b.x && a.y < b.y + b.height && a.y + a.height > b.y
}

test.describe('touch and mobile layout', () => {
  test.skip(({ isMobile }) => !isMobile, 'touch-only checks')

  test('tapping cards, checkpoints and the popup close button works', async ({ page }) => {
    // Narrow phone: the tightest case for the popup and map controls.
    await page.setViewportSize({ width: 360, height: 780 })
    const data = threeRoutes()
    await mockApi(page, data)
    await analyzeTrip(page)

    await page.getByRole('article', { name: /^Route 3, rank/ }).getByRole('button').tap()
    await expect(page.locator('path.route-line-route-3')).toHaveAttribute('stroke-width', '6')

    // Tap a checkpoint marker directly on the map.
    await page.locator('.leaflet-container').scrollIntoViewIfNeeded()
    const marker = page.locator('path.checkpoint-10')
    const box = (await marker.boundingBox())!
    await page.touchscreen.tap(box.x + box.width / 2, box.y + box.height / 2)
    const popup = page.locator('.leaflet-popup')
    await expect(popup).toBeVisible()
    await expect(popup).toContainText('Checkpoint 10')

    // The close button must be a comfortable target and clear of the zoom control.
    const close = page.locator('.leaflet-popup-close-button')
    const closeBox = (await close.boundingBox())!
    const zoomBox = (await page.locator('.leaflet-control-zoom').boundingBox())!
    expect(closeBox.width).toBeGreaterThanOrEqual(32)
    expect(closeBox.height).toBeGreaterThanOrEqual(32)
    expect(intersects(closeBox, zoomBox), 'close button overlaps zoom control').toBe(false)
    expect(intersects((await popup.boundingBox())!, zoomBox), 'popup overlaps zoom control').toBe(false)
    await close.tap()
    await expect(popup).toBeHidden()

    // Popup opened from the table also clears the zoom control.
    await page.getByText('Checkpoint details: Route 3').tap()
    await page.getByRole('button', { name: 'Show Start on the map' }).tap()
    await expect(popup).toBeVisible()
    expect(intersects((await popup.boundingBox())!, zoomBox), 'popup overlaps zoom control').toBe(false)
  })

  test('page never scrolls sideways and the map follows the recommendation', async ({ page }) => {
    await mockApi(page, threeRoutes())
    await analyzeTrip(page)
    const overflow = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth)
    expect(overflow).toBeLessThanOrEqual(0)

    const banner = (await page.getByText('Recommended: Route 1', { exact: true }).boundingBox())!
    const map = (await page.getByRole('region', { name: /Route map\. Arrow keys/ }).boundingBox())!
    const firstCard = (await page.getByRole('article').first().boundingBox())!
    expect(banner.y).toBeLessThan(map.y)
    expect(map.y).toBeLessThan(firstCard.y)
  })
})

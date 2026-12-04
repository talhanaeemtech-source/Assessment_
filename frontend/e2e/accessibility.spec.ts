import AxeBuilder from '@axe-core/playwright'
import type { Locator, Page } from '@playwright/test'

import { analyzeTrip, expect, incompleteWeather, mockApi, test, threeRoutes } from './fixtures.ts'

/** Presses Tab until `target` has focus, proving it is reachable by keyboard in DOM order. */
async function tabTo(page: Page, target: Locator, max = 60) {
  for (let i = 0; i < max; i++) {
    await page.keyboard.press('Tab')
    if (await target.evaluate((el) => el === document.activeElement).catch(() => false)) return
  }
  throw new Error('focus target not reached with Tab')
}

async function axe(page: Page) {
  const results = await new AxeBuilder({ page }).withTags(['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa']).analyze()
  return results.violations.map((v) => `${v.id} (${v.impact}): ${v.nodes.length} node(s) – ${v.nodes.map((n) => n.target.join(' ') + ' ' + (n.any[0]?.message ?? '')).join(' | ')}`)
}

test.describe('accessibility', () => {
  test('whole journey works with the keyboard only', async ({ page, isMobile }) => {
    test.skip(isMobile, 'keyboard journey runs on desktop')
    await mockApi(page, threeRoutes())
    await page.goto('/')

    await tabTo(page, page.getByRole('combobox', { name: /origin/i }))
    await page.keyboard.type('Chicago')
    await expect(page.getByRole('option', { name: 'Chicago, IL, USA' })).toBeVisible()
    await page.keyboard.press('ArrowDown')
    await page.keyboard.press('Enter')
    await expect(page.getByRole('combobox', { name: /origin/i })).toHaveValue('Chicago, IL, USA')

    await page.keyboard.press('Tab')
    await page.keyboard.type('Denver')
    await expect(page.getByRole('option', { name: 'Denver, CO, USA' })).toBeVisible()
    await page.keyboard.press('Enter')
    await expect(page.getByRole('combobox', { name: /destination/i })).toHaveValue('Denver, CO, USA')

    await tabTo(page, page.getByRole('button', { name: /analyze routes/i }))
    await page.keyboard.press('Enter')
    await expect(page.getByText('Recommended: Route 1', { exact: true })).toBeVisible()

    // Slider and heatmap toggle are reachable and operable.
    await tabTo(page, page.getByRole('slider'))
    await page.keyboard.press('End')
    await expect(page.getByRole('slider')).toHaveAttribute('aria-valuetext', /^Departure \+ 48 h/)

    // Select a route card with Space.
    await tabTo(page, page.getByRole('article', { name: 'Route 3, rank 2' }).getByRole('button'))
    await page.keyboard.press('Space')
    await expect(page.getByRole('article', { name: 'Route 3, rank 2' }).getByRole('button')).toHaveAttribute('aria-pressed', 'true')

    // Open the checkpoint table and focus a checkpoint on the map.
    await tabTo(page, page.locator('summary', { hasText: 'Checkpoint details' }))
    await page.keyboard.press('Enter')
    await tabTo(page, page.getByRole('button', { name: 'Show Checkpoint 2 on the map' }))
    await page.keyboard.press('Enter')
    await expect(page.locator('.leaflet-popup-content')).toContainText('Checkpoint 2')
    await expect(page.getByRole('status').filter({ hasText: 'Map showing Checkpoint 2 on Route 3' })).toBeAttached()
  })

  test('form errors are announced and linked to their fields', async ({ page }) => {
    await mockApi(page, threeRoutes())
    await page.goto('/')
    await page.getByRole('button', { name: /analyze routes/i }).click()
    const origin = page.getByRole('combobox', { name: /origin/i })
    await expect(origin).toHaveAttribute('aria-invalid', 'true')
    const describedBy = (await origin.getAttribute('aria-describedby')) ?? ''
    const descriptions = await Promise.all(describedBy.split(' ').map((id) => page.locator(`[id="${id}"]`).textContent()))
    expect(descriptions.join(' ')).toContain('Select an origin from the list.')
  })

  test('no WCAG A/AA violations before and after analysis', async ({ page }) => {
    await mockApi(page, incompleteWeather())
    await page.goto('/')
    await expect(page.getByRole('button', { name: /analyze routes/i })).toBeVisible()
    expect(await axe(page)).toEqual([])

    await analyzeTrip(page)
    await page.getByText('Checkpoint details: Route 1').click()
    await page.getByRole('button', { name: 'Show Checkpoint 6 on the map' }).click()
    await expect(page.locator('.leaflet-popup-content')).toBeVisible()
    expect(await axe(page)).toEqual([])
  })

  test('layout has no sideways scrolling from phone to desktop widths', async ({ page, isMobile }) => {
    test.skip(isMobile, 'viewport sweep runs once')
    await mockApi(page, threeRoutes())
    await analyzeTrip(page)
    for (const width of [320, 390, 768, 1024, 1280, 1920]) {
      await page.setViewportSize({ width, height: 900 })
      const overflow = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth)
      expect(overflow, `horizontal overflow at ${width}px`).toBeLessThanOrEqual(0)
      // Map stays usable at every width.
      const map = (await page.locator('.leaflet-container').boundingBox())!
      expect(map.height, `map height at ${width}px`).toBeGreaterThanOrEqual(300)
    }
  })
})

import { defineConfig, devices } from '@playwright/test'

/**
 * End-to-end tests run the real frontend in a browser with the API mocked at the network layer
 * (recorded real responses in e2e/fixtures). No backend, API key or external service is needed;
 * map tiles are stubbed so runs are deterministic and offline.
 */
const PORT = 5180

export default defineConfig({
  testDir: './e2e',
  fullyParallel: true,
  forbidOnly: Boolean(process.env.CI),
  retries: process.env.CI ? 1 : 0,
  reporter: process.env.CI ? 'github' : 'list',
  timeout: 30_000,
  use: {
    baseURL: `http://127.0.0.1:${PORT}`,
    timezoneId: 'America/Chicago',
    locale: 'en-US',
    trace: 'retain-on-failure',
  },
  projects: [
    { name: 'desktop', use: { ...devices['Desktop Chrome'], viewport: { width: 1440, height: 900 } } },
    { name: 'mobile', use: { ...devices['Pixel 7'] } },
  ],
  // Test the production build (what Netlify serves), not the dev server: dev-only behaviour such
  // as React StrictMode double-mounting can hide bugs.
  webServer: {
    command: `npx vite build --outDir dist-e2e --emptyOutDir && npx vite preview --outDir dist-e2e --port ${PORT} --strictPort --host 127.0.0.1`,
    url: `http://127.0.0.1:${PORT}`,
    reuseExistingServer: false,
    timeout: 120_000,
  },
})

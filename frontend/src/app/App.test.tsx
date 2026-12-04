import { screen } from '@testing-library/react'

import { jsonResponse, renderWithProviders } from '@/test/utils'

import { App } from './App'

describe('App shell', () => {
  it('shows the server as ready when the health check succeeds', async () => {
    vi.spyOn(globalThis, 'fetch').mockResolvedValue(jsonResponse({ status: 'ok' }))

    renderWithProviders(<App />)

    expect(screen.getByRole('heading', { name: /weather-aware truck routing/i })).toBeVisible()
    expect(await screen.findByText('Server ready')).toBeVisible()
  })

  it('shows the server as unreachable when the health check fails', async () => {
    vi.spyOn(globalThis, 'fetch').mockRejectedValue(new TypeError('Failed to fetch'))

    renderWithProviders(<App />)

    expect(await screen.findByText('Server unreachable', {}, { timeout: 5000 })).toBeVisible()
  })
})

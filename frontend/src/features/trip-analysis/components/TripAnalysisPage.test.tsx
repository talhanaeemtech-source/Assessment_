import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'

import { jsonResponse, renderWithProviders } from '@/test/utils'

import { makeAnalysis } from '../test/fixtures'
import { TripAnalysisPage } from './TripAnalysisPage'

type Handler = (url: URL, init?: RequestInit) => Response | Promise<Response>

function mockApi(analyze: Handler) {
  return vi.spyOn(globalThis, 'fetch').mockImplementation(async (input, init) => {
    const url = new URL(String(input), 'http://localhost')
    if (url.pathname.endsWith('/geocoding/search/')) {
      const q = url.searchParams.get('q') ?? ''
      const results = q.startsWith('Chi')
        ? [{ label: 'Chicago, IL, USA', lat: 41.879, lon: -87.66 }]
        : [{ label: 'Denver, CO, USA', lat: 39.741, lon: -104.986 }]
      return jsonResponse({ results })
    }
    if (url.pathname.endsWith('/trips/analyze/')) return analyze(url, init)
    throw new Error(`unexpected request ${url.pathname}`)
  })
}

async function pickPlace(label: RegExp, text: string, option: string) {
  const user = userEvent.setup()
  await user.type(screen.getByRole('combobox', { name: label }), text)
  await user.click(await screen.findByRole('option', { name: option }))
}

async function fillAndSubmit() {
  await pickPlace(/origin/i, 'Chic', 'Chicago, IL, USA')
  await pickPlace(/destination/i, 'Denv', 'Denver, CO, USA')
  await userEvent.click(screen.getByRole('button', { name: /analyze routes/i }))
}

describe('TripAnalysisPage', () => {
  it('validates before calling the API', async () => {
    const fetchSpy = mockApi(() => jsonResponse(makeAnalysis()))
    renderWithProviders(<TripAnalysisPage />)
    const weight = screen.getByLabelText(/load weight/i)
    await userEvent.clear(weight)
    await userEvent.type(weight, '0')
    await userEvent.click(screen.getByRole('button', { name: /analyze routes/i }))

    expect(await screen.findByText('Select an origin from the list.')).toBeVisible()
    expect(screen.getByText('Select a destination from the list.')).toBeVisible()
    expect(screen.getByText('Load weight must be greater than 0 lb.')).toBeVisible()
    expect(screen.getByRole('combobox', { name: /origin/i })).toHaveAttribute('aria-invalid', 'true')
    expect(fetchSpy.mock.calls.some(([u]) => String(u).includes('analyze'))).toBe(false)
  })

  it('submits a validated request and shows the recommendation and routes', async () => {
    let body: Record<string, unknown> | undefined
    mockApi((_url, init) => {
      body = JSON.parse(String(init?.body)) as Record<string, unknown>
      return jsonResponse(makeAnalysis())
    })
    renderWithProviders(<TripAnalysisPage />)
    await fillAndSubmit()

    expect(await screen.findByText('Recommended: Route 1')).toBeVisible()
    expect(screen.getAllByRole('article')).toHaveLength(3)
    expect(body).toMatchObject({
      origin: { label: 'Chicago, IL, USA', lat: 41.879, lon: -87.66 },
      destination: { label: 'Denver, CO, USA', lat: 39.741, lon: -104.986 },
      load_weight_lb: 40000,
      checkpoint_interval_miles: 25,
    })
    expect(String(body?.departure_time)).toMatch(/^\d{4}-\d{2}-\d{2}T\d{2}:00:00[+-]\d{2}:\d{2}$/)

    const recommended = screen.getByRole('article', { name: 'Route 1, rank 1' })
    expect(within(recommended).getByRole('button')).toHaveAttribute('aria-pressed', 'true')
    await userEvent.click(within(screen.getByRole('article', { name: 'Route 2, rank 3' })).getByRole('button'))
    expect(within(recommended).getByRole('button')).toHaveAttribute('aria-pressed', 'false')
  })

  it('sends the chosen checkpoint interval', async () => {
    let body: Record<string, unknown> | undefined
    mockApi((_u, init) => {
      body = JSON.parse(String(init?.body)) as Record<string, unknown>
      return jsonResponse(makeAnalysis())
    })
    renderWithProviders(<TripAnalysisPage />)
    await userEvent.click(screen.getByLabelText('10 mi'))
    await fillAndSubmit()
    await screen.findByText('Recommended: Route 1')
    expect(body?.checkpoint_interval_miles).toBe(10)
  })

  it('shows a loading state while analyzing', async () => {
    let release: (r: Response) => void = () => {}
    mockApi(() => new Promise<Response>((resolve) => (release = resolve)))
    renderWithProviders(<TripAnalysisPage />)
    await fillAndSubmit()
    expect(await screen.findByText(/Finding truck routes/)).toBeVisible()
    expect(screen.getByRole('button', { name: /analyzing routes/i })).toBeDisabled()
    release(jsonResponse(makeAnalysis()))
    expect(await screen.findByText('Recommended: Route 1')).toBeVisible()
  })

  it('shows provider errors with a reference id', async () => {
    mockApi(() =>
      jsonResponse(
        { error: { code: 'provider_timeout', message: 'x', details: {} }, request_id: 'req-9' },
        { status: 504 },
      ),
    )
    renderWithProviders(<TripAnalysisPage />)
    await fillAndSubmit()
    const alert = await screen.findByRole('alert')
    expect(alert).toHaveTextContent('A data provider took too long to respond. Please try again.')
    expect(alert).toHaveTextContent('Reference: req-9')
  })

  it('maps backend validation errors onto form fields', async () => {
    mockApi(() =>
      jsonResponse(
        {
          error: {
            code: 'validation_error',
            message: 'The request contains invalid fields.',
            details: { fields: { departure_time: ['Departure time cannot be in the past.'] } },
          },
          request_id: 'req-1',
        },
        { status: 400 },
      ),
    )
    renderWithProviders(<TripAnalysisPage />)
    await fillAndSubmit()
    await waitFor(() =>
      expect(screen.getByLabelText(/departure/i)).toHaveAttribute('aria-invalid', 'true'),
    )
    expect(screen.getByText('Departure time cannot be in the past.')).toBeVisible()
  })

  it('shows partial results with warnings rather than hiding them', async () => {
    mockApi(() =>
      jsonResponse(
        makeAnalysis({
          status: 'partial',
          warnings: ['Weather data could not be retrieved for 3 of 120 sample locations.'],
        }),
      ),
    )
    renderWithProviders(<TripAnalysisPage />)
    await fillAndSubmit()
    expect(await screen.findByText('Partial forecast')).toBeVisible()
    expect(screen.getByText(/could not be retrieved for 3 of 120/)).toBeVisible()
  })
})

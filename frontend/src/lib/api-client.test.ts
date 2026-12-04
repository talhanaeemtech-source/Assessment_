import { z } from 'zod'

import { jsonResponse } from '@/test/utils'

import { ApiError, apiRequest } from './api-client'

const schema = z.object({ value: z.number() })

function mockFetch(impl: (input: RequestInfo | URL, init?: RequestInit) => Promise<Response>) {
  return vi.spyOn(globalThis, 'fetch').mockImplementation(impl)
}

async function captureError(promise: Promise<unknown>): Promise<ApiError> {
  try {
    await promise
  } catch (error) {
    if (error instanceof ApiError) return error
    throw error
  }
  throw new Error('expected the request to fail')
}

describe('apiRequest', () => {
  it('returns schema-validated data and sends JSON bodies', async () => {
    const fetchSpy = mockFetch(async () => jsonResponse({ value: 3 }))

    const data = await apiRequest('trips/analyze/', {
      method: 'POST',
      body: { a: 1 },
      schema,
    })

    expect(data).toEqual({ value: 3 })
    const [url, init] = fetchSpy.mock.calls[0]!
    expect(url).toBe('/api/v1/trips/analyze/')
    expect(init?.body).toBe('{"a":1}')
    expect(new Headers(init?.headers).get('Content-Type')).toBe('application/json')
  })

  it('encodes query parameters', async () => {
    const fetchSpy = mockFetch(async () => jsonResponse({ value: 1 }))

    await apiRequest('geocoding/search/', { query: { q: 'St. Louis, MO' }, schema })

    expect(fetchSpy.mock.calls[0]![0]).toBe('/api/v1/geocoding/search/?q=St.+Louis%2C+MO')
  })

  it('maps the backend error envelope to ApiError', async () => {
    mockFetch(async () =>
      jsonResponse(
        {
          error: { code: 'validation_error', message: 'Invalid fields.', details: { fields: {} } },
          request_id: 'req-123',
        },
        { status: 400 },
      ),
    )

    const error = await captureError(apiRequest('x/', { schema }))

    expect(error).toMatchObject({
      kind: 'http',
      status: 400,
      code: 'validation_error',
      message: 'Invalid fields.',
      requestId: 'req-123',
    })
  })

  it('handles non-JSON error bodies', async () => {
    mockFetch(async () => new Response('<html>Bad gateway</html>', { status: 502 }))

    const error = await captureError(apiRequest('x/', { schema }))

    expect(error).toMatchObject({ kind: 'http', status: 502, code: 'http_error' })
  })

  it('rejects responses that do not match the schema', async () => {
    mockFetch(async () => jsonResponse({ value: 'not-a-number' }))

    const error = await captureError(apiRequest('x/', { schema }))

    expect(error.kind).toBe('invalid_response')
  })

  it('reports network failures', async () => {
    mockFetch(async () => {
      throw new TypeError('Failed to fetch')
    })

    const error = await captureError(apiRequest('x/', { schema }))

    expect(error).toMatchObject({ kind: 'network', code: 'network_error' })
  })

  it('reports timeouts distinctly from network failures', async () => {
    mockFetch(
      (_input, init) =>
        new Promise((_resolve, reject) => {
          init?.signal?.addEventListener('abort', () =>
            reject(new DOMException('aborted', 'AbortError')),
          )
        }),
    )

    const error = await captureError(apiRequest('x/', { schema, timeoutMs: 10 }))

    expect(error).toMatchObject({ kind: 'timeout', code: 'client_timeout' })
  })
})

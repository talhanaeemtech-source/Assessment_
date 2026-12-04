import { z } from 'zod'

/** Base URL including the `/api/v1` prefix. Dev default relies on the Vite proxy. */
export const API_BASE_URL: string = (import.meta.env.VITE_API_BASE_URL ?? '').trim() || '/api/v1'

const DEFAULT_TIMEOUT_MS = 30_000

const errorEnvelopeSchema = z.object({
  error: z.object({
    code: z.string(),
    message: z.string(),
    details: z.record(z.string(), z.unknown()).optional(),
  }),
  request_id: z.string().optional(),
})

export type ApiErrorKind = 'http' | 'network' | 'timeout' | 'invalid_response' | 'aborted'

/** Every failure from the API client is an ApiError, so callers only handle one shape. */
export class ApiError extends Error {
  readonly kind: ApiErrorKind
  readonly status: number | null
  readonly code: string
  readonly requestId: string | null
  readonly details: Record<string, unknown>

  constructor(params: {
    kind: ApiErrorKind
    message: string
    code: string
    status?: number | null
    requestId?: string | null
    details?: Record<string, unknown>
  }) {
    super(params.message)
    this.name = 'ApiError'
    this.kind = params.kind
    this.code = params.code
    this.status = params.status ?? null
    this.requestId = params.requestId ?? null
    this.details = params.details ?? {}
  }
}

export interface ApiRequestOptions<TSchema extends z.ZodType> {
  method?: 'GET' | 'POST'
  query?: Record<string, string>
  body?: unknown
  schema: TSchema
  signal?: AbortSignal
  timeoutMs?: number
}

function buildUrl(path: string, query?: Record<string, string>): string {
  const base = API_BASE_URL.replace(/\/+$/, '')
  const url = `${base}/${path.replace(/^\/+/, '')}`
  if (!query || Object.keys(query).length === 0) return url
  return `${url}?${new URLSearchParams(query).toString()}`
}

async function readJson(response: Response): Promise<unknown> {
  const text = await response.text()
  if (!text) return null
  try {
    return JSON.parse(text) as unknown
  } catch {
    return null
  }
}

/**
 * Perform a JSON request and validate the response against `schema` at runtime.
 * The backend contract is enforced here, so the UI never renders unvalidated data.
 */
export async function apiRequest<TSchema extends z.ZodType>(
  path: string,
  options: ApiRequestOptions<TSchema>,
): Promise<z.infer<TSchema>> {
  const { method = 'GET', query, body, schema, signal, timeoutMs = DEFAULT_TIMEOUT_MS } = options
  const timeoutSignal = AbortSignal.timeout(timeoutMs)
  const combinedSignal = signal ? AbortSignal.any([signal, timeoutSignal]) : timeoutSignal

  let response: Response
  try {
    response = await fetch(buildUrl(path, query), {
      method,
      headers: {
        Accept: 'application/json',
        ...(body === undefined ? {} : { 'Content-Type': 'application/json' }),
      },
      body: body === undefined ? undefined : JSON.stringify(body),
      signal: combinedSignal,
    })
  } catch (error) {
    if (timeoutSignal.aborted) {
      throw new ApiError({
        kind: 'timeout',
        code: 'client_timeout',
        message: 'The server took too long to respond. Please try again.',
      })
    }
    if (signal?.aborted) {
      throw new ApiError({ kind: 'aborted', code: 'aborted', message: 'The request was cancelled.' })
    }
    throw new ApiError({
      kind: 'network',
      code: 'network_error',
      message: 'Could not reach the server. Check your connection and try again.',
      details: { cause: error instanceof Error ? error.message : String(error) },
    })
  }

  const requestId = response.headers.get('X-Request-ID')
  const payload = await readJson(response)

  if (!response.ok) {
    const envelope = errorEnvelopeSchema.safeParse(payload)
    if (envelope.success) {
      throw new ApiError({
        kind: 'http',
        status: response.status,
        code: envelope.data.error.code,
        message: envelope.data.error.message,
        details: envelope.data.error.details ?? {},
        requestId: envelope.data.request_id ?? requestId,
      })
    }
    throw new ApiError({
      kind: 'http',
      status: response.status,
      code: 'http_error',
      message: `The server returned an unexpected error (HTTP ${response.status}).`,
      requestId,
    })
  }

  const parsed = schema.safeParse(payload)
  if (!parsed.success) {
    throw new ApiError({
      kind: 'invalid_response',
      status: response.status,
      code: 'invalid_response',
      message: 'The server returned data in an unexpected format.',
      requestId,
      details: { issues: parsed.error.issues.slice(0, 5) },
    })
  }
  return parsed.data
}

import { ApiError } from '@/lib/api-client'

import type { ServerFieldErrors } from './form-request'

function firstMessage(value: unknown): string | undefined {
  if (typeof value === 'string') return value
  if (Array.isArray(value)) return value.map(firstMessage).find(Boolean)
  if (value && typeof value === 'object') return Object.values(value).map(firstMessage).find(Boolean)
  return undefined
}

/** Backend validation details → one message per top-level field. */
export function serverFieldErrors(error: unknown): ServerFieldErrors | undefined {
  if (!(error instanceof ApiError) || error.code !== 'validation_error') return undefined
  const fields = error.details.fields
  if (!fields || typeof fields !== 'object') return undefined
  const result: Record<string, string> = {}
  for (const [field, value] of Object.entries(fields)) {
    const message = firstMessage(value)
    if (message) result[field === 'non_field_errors' ? 'destination' : field] = message
  }
  return result
}

const FRIENDLY: Record<string, string> = {
  no_route_found: 'No truck route could be found between these places.',
  analysis_too_large:
    'This trip needs too many weather samples. Choose a larger checkpoint interval and try again.',
  provider_timeout: 'A data provider took too long to respond. Please try again.',
  provider_rate_limited: 'A data provider is busy (rate limit reached). Please retry in a minute.',
  provider_unavailable: 'A data provider is temporarily unavailable. Please try again shortly.',
  provider_not_configured: 'The server is missing provider configuration. Contact the operator.',
  rate_limited: 'Too many analyses in a short time. Please wait a moment and retry.',
}

export function describeError(error: unknown): { title: string; message: string; requestId: string | null } {
  if (error instanceof ApiError) {
    if (error.code === 'validation_error') {
      return { title: 'Check the highlighted fields', message: error.message, requestId: error.requestId }
    }
    // Prefer the backend's message where it is specific (e.g. "exceeds maximum route length").
    const message =
      error.code === 'no_route_found' && error.message ? error.message : FRIENDLY[error.code] ?? error.message
    return { title: 'Analysis failed', message, requestId: error.requestId }
  }
  return { title: 'Analysis failed', message: 'An unexpected error occurred.', requestId: null }
}

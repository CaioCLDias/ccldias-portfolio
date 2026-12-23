/** Every failed request becomes an ApiError, mirroring the backend envelope `{"error": {...}}`. */
export class ApiError extends Error {
  constructor(
    readonly status: number,
    readonly code: string,
    message: string,
    readonly details: Record<string, unknown> = {},
  ) {
    super(message)
    this.name = 'ApiError'
  }

  get isUnauthenticated(): boolean {
    return this.status === 401
  }

  get isNotFound(): boolean {
    return this.status === 404
  }
}

interface ErrorEnvelope {
  error: { code: string; message: string; details?: Record<string, unknown> }
}

function isErrorEnvelope(body: unknown): body is ErrorEnvelope {
  if (typeof body !== 'object' || body === null || !('error' in body)) return false
  const error = (body as { error: unknown }).error
  return typeof error === 'object' && error !== null && 'code' in error && 'message' in error
}

export function toApiError(status: number, body: unknown): ApiError {
  if (isErrorEnvelope(body)) {
    const { code, message, details } = body.error
    return new ApiError(status, code, message, details ?? {})
  }
  if (status === 413) {
    return new ApiError(status, 'payload_too_large', 'The request body is too large.')
  }
  return new ApiError(status, 'unexpected_response', `Unexpected response (HTTP ${status}).`)
}

export const networkError = (): ApiError =>
  new ApiError(0, 'network_error', 'The server could not be reached.')

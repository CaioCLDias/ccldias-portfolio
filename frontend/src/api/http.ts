import { ApiError, networkError, toApiError } from './errors'

type Method = 'GET' | 'POST' | 'PUT' | 'DELETE'
type Query = Record<string, string | number | undefined>

export interface RequestOptions {
  query?: Query
  body?: unknown
  signal?: AbortSignal
}

export interface HttpClient {
  request<T>(method: Method, path: string, options?: RequestOptions): Promise<T>
  /** POST that answers with a stream (Server-Sent Events); errors before the stream are ApiErrors. */
  stream(path: string, options?: RequestOptions): Promise<ReadableStream<Uint8Array>>
}

export const CSRF_COOKIE = '__Host-csrf'
export const CSRF_HEADER = 'X-CSRF-Token'

export function readCookie(name: string, cookies: string = document.cookie): string | undefined {
  const prefix = `${name}=`
  const match = cookies.split('; ').find((part) => part.startsWith(prefix))
  return match ? decodeURIComponent(match.slice(prefix.length)) : undefined
}

function buildUrl(baseUrl: string, path: string, query?: Query): string {
  const params = new URLSearchParams()
  for (const [key, value] of Object.entries(query ?? {})) {
    if (value !== undefined) params.set(key, String(value))
  }
  const search = params.toString()
  return `${baseUrl}${path}${search ? `?${search}` : ''}`
}

async function parseBody(response: Response): Promise<unknown> {
  if (response.status === 204) return undefined
  const type = response.headers.get('content-type') ?? ''
  return type.includes('application/json') ? response.json() : undefined
}

function encodeBody(body: unknown): BodyInit | undefined {
  if (body === undefined || body instanceof FormData) return body
  return JSON.stringify(body)
}

/**
 * The only place that talks to the network. The session lives in the backend's httpOnly cookie;
 * the client only echoes the CSRF cookie in a header on mutations.
 */
export function createHttpClient(
  baseUrl = '/api/v1',
  fetchFn: typeof fetch = (...args) => fetch(...args),
  readCsrfToken: () => string | undefined = () => readCookie(CSRF_COOKIE),
): HttpClient {
  async function send(
    method: Method,
    path: string,
    options: RequestOptions,
    accept: string,
  ): Promise<Response> {
    const headers: Record<string, string> = { Accept: accept }
    const body = encodeBody(options.body)
    // A FormData body sets its own multipart Content-Type (with the boundary).
    if (typeof body === 'string') headers['Content-Type'] = 'application/json'
    if (method !== 'GET') {
      const csrf = readCsrfToken()
      if (csrf) headers[CSRF_HEADER] = csrf
    }

    let response: Response
    try {
      response = await fetchFn(buildUrl(baseUrl, path, options.query), {
        method,
        headers,
        credentials: 'same-origin',
        body,
        signal: options.signal,
      })
    } catch (error) {
      if (error instanceof DOMException && error.name === 'AbortError') throw error
      throw networkError()
    }
    if (!response.ok) {
      throw toApiError(response.status, await parseBody(response).catch(() => undefined))
    }
    return response
  }

  return {
    async request<T>(method: Method, path: string, options: RequestOptions = {}): Promise<T> {
      const response = await send(method, path, options, 'application/json')
      return (await parseBody(response).catch(() => undefined)) as T
    },

    async stream(path: string, options: RequestOptions = {}): Promise<ReadableStream<Uint8Array>> {
      const response = await send('POST', path, options, 'text/event-stream')
      if (!response.body) throw toApiError(response.status, undefined)
      return response.body
    },
  }
}

export { ApiError }

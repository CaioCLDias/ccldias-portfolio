import { describe, expect, it, vi } from 'vitest'

import { ApiError } from '@/api/errors'
import { createHttpClient, CSRF_HEADER, readCookie } from '@/api/http'

function respond(status: number, body?: unknown): Response {
  return new Response(body === undefined ? null : JSON.stringify(body), {
    status,
    headers: body === undefined ? {} : { 'content-type': 'application/json' },
  })
}

describe('createHttpClient', () => {
  it('builds the URL with query parameters and parses JSON', async () => {
    const fetchFn = vi.fn().mockResolvedValue(respond(200, { ok: true }))
    const http = createHttpClient('/api/v1', fetchFn)

    const result = await http.request('GET', '/resume', { query: { lang: 'en', skip: undefined } })

    expect(result).toEqual({ ok: true })
    const [url, init] = fetchFn.mock.calls[0]!
    expect(url).toBe('/api/v1/resume?lang=en')
    expect(init.credentials).toBe('same-origin')
    expect(init.headers[CSRF_HEADER]).toBeUndefined()
  })

  it('sends the CSRF cookie as a header on mutations', async () => {
    const fetchFn = vi.fn().mockResolvedValue(respond(204))
    const http = createHttpClient('/api/v1', fetchFn, () => 'abc123')

    await expect(http.request('POST', '/admin/auth/logout')).resolves.toBeUndefined()

    expect(fetchFn.mock.calls[0]![1].headers[CSRF_HEADER]).toBe('abc123')
  })

  it('turns the error envelope into an ApiError', async () => {
    const envelope = { error: { code: 'invalid_credentials', message: 'Nope', details: { a: 1 } } }
    const http = createHttpClient('/api/v1', vi.fn().mockResolvedValue(respond(401, envelope)))

    const error = await http.request('POST', '/x', { body: {} }).catch((e: unknown) => e)

    expect(error).toBeInstanceOf(ApiError)
    expect(error).toMatchObject({ status: 401, code: 'invalid_credentials', details: { a: 1 } })
    expect((error as ApiError).isUnauthenticated).toBe(true)
  })

  it('reports unexpected bodies and network failures with stable codes', async () => {
    const broken = createHttpClient('/api', vi.fn().mockResolvedValue(new Response('oops', { status: 502 })))
    await expect(broken.request('GET', '/x')).rejects.toMatchObject({ code: 'unexpected_response' })

    const tooLarge = createHttpClient('/api', vi.fn().mockResolvedValue(new Response('', { status: 413 })))
    await expect(tooLarge.request('POST', '/x')).rejects.toMatchObject({ code: 'payload_too_large' })

    const offline = createHttpClient('/api', vi.fn().mockRejectedValue(new TypeError('fetch failed')))
    await expect(offline.request('GET', '/x')).rejects.toMatchObject({ code: 'network_error', status: 0 })
  })
})

describe('readCookie', () => {
  it('finds one cookie among many', () => {
    expect(readCookie('b', 'a=1; b=two%20words; c=3')).toBe('two words')
    expect(readCookie('missing', 'a=1')).toBeUndefined()
  })
})

describe('multipart uploads', () => {
  it('sends FormData as is, letting the browser set the multipart boundary', async () => {
    const fetchFn = vi.fn().mockResolvedValue(respond(201, { id: 1 }))
    const http = createHttpClient('/api/v1', fetchFn, () => 'tok')
    const form = new FormData()
    form.append('file', new File(['x'], 'a.png', { type: 'image/png' }))

    await http.request('POST', '/admin/media', { body: form })

    const init = fetchFn.mock.calls[0]![1]
    expect(init.body).toBe(form)
    expect(init.headers['Content-Type']).toBeUndefined()
    expect(init.headers[CSRF_HEADER]).toBe('tok')
  })
})

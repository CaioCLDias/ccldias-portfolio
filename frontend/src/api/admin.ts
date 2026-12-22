import type { HttpClient } from './http'
import type { AdminMe, ContentItem, ContentWrite, LoginRequest, Translation } from './types'

export interface AdminApi {
  login(credentials: LoginRequest): Promise<void>
  me(): Promise<AdminMe>
  logout(): Promise<void>
  list(resource: string): Promise<ContentItem[]>
  get(resource: string, id: number): Promise<ContentItem>
  create(resource: string, write: ContentWrite): Promise<ContentItem>
  update(resource: string, id: number, write: ContentWrite): Promise<ContentItem>
  remove(resource: string, id: number): Promise<void>
  review(translationId: number): Promise<Translation>
}

const base = '/admin'

export const createAdminApi = (http: HttpClient): AdminApi => ({
  login: (credentials) => http.request('POST', `${base}/auth/login`, { body: credentials }),
  me: () => http.request('GET', `${base}/auth/me`),
  logout: () => http.request('POST', `${base}/auth/logout`),
  list: (resource) => http.request('GET', `${base}/${resource}`),
  get: (resource, id) => http.request('GET', `${base}/${resource}/${id}`),
  create: (resource, write) => http.request('POST', `${base}/${resource}`, { body: write }),
  update: (resource, id, write) =>
    http.request('PUT', `${base}/${resource}/${id}`, { body: write }),
  remove: (resource, id) => http.request('DELETE', `${base}/${resource}/${id}`),
  review: (translationId) => http.request('POST', `${base}/translations/${translationId}/review`),
})

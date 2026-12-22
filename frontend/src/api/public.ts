import type { HttpClient } from './http'
import type { Locale, Resume } from './types'

export interface PublicApi {
  resume(lang: Locale, signal?: AbortSignal): Promise<Resume>
}

export const createPublicApi = (http: HttpClient): PublicApi => ({
  resume: (lang, signal) => http.request<Resume>('GET', '/resume', { query: { lang }, signal }),
})

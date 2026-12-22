import type { HttpClient } from './http'
import type { MediaItem } from './types'

export interface MediaApi {
  list(): Promise<MediaItem[]>
  upload(file: File): Promise<MediaItem>
  remove(id: number): Promise<void>
}

const base = '/admin/media'

export function createMediaApi(http: HttpClient): MediaApi {
  return {
    list: () => http.request('GET', base),
    upload: (file) => {
      const form = new FormData()
      form.append('file', file)
      return http.request('POST', base, { body: form })
    },
    remove: (id) => http.request('DELETE', `${base}/${id}`),
  }
}

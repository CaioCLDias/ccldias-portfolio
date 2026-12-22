import { ref } from 'vue'

import { ApiError, mediaApi } from '@/api'
import type { MediaItem } from '@/api/types'

/** Mirrors the backend limit so an oversized file is refused before it is sent. */
export const MAX_UPLOAD_BYTES = 5 * 1024 * 1024
export const ACCEPTED_TYPES = 'image/jpeg,image/png,image/webp'

const tooLarge = () => new ApiError(422, 'media_too_large', 'The image is larger than 5 MB.')

/** Uploads, lists and deletes the images stored in the media library. */
export function useMediaLibrary() {
  const items = ref<MediaItem[]>([])
  const loaded = ref(false)
  const busy = ref(false)
  const error = ref<unknown>()

  async function run<T>(action: () => Promise<T>): Promise<T | undefined> {
    busy.value = true
    error.value = undefined
    try {
      return await action()
    } catch (cause) {
      error.value = cause
      return undefined
    } finally {
      busy.value = false
    }
  }

  async function load(): Promise<void> {
    const list = await run(() => mediaApi.list())
    if (list) {
      items.value = list
      loaded.value = true
    }
  }

  async function upload(file: File): Promise<MediaItem | undefined> {
    if (file.size > MAX_UPLOAD_BYTES) {
      error.value = tooLarge()
      return undefined
    }
    const created = await run(() => mediaApi.upload(file))
    if (created && !items.value.some((item) => item.id === created.id)) {
      items.value = [created, ...items.value]
    }
    return created
  }

  async function remove(item: MediaItem): Promise<boolean> {
    const done = await run(async () => {
      await mediaApi.remove(item.id)
      return true
    })
    if (done) items.value = items.value.filter((other) => other.id !== item.id)
    return done ?? false
  }

  return { items, loaded, busy, error, load, upload, remove }
}

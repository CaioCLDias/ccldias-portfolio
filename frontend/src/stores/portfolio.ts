import { defineStore } from 'pinia'
import { ref } from 'vue'

import { ApiError, publicApi } from '@/api'
import type { Locale, Resume } from '@/api/types'

/** Public content, fetched once per language through `/resume` and shared by every page. */
export const usePortfolioStore = defineStore('portfolio', () => {
  const resumes = ref<Partial<Record<Locale, Resume>>>({})
  const errors = ref<Partial<Record<Locale, ApiError>>>({})
  const pending = new Map<Locale, Promise<void>>()

  function load(locale: Locale, force = false): Promise<void> {
    if (!force && resumes.value[locale]) return Promise.resolve()
    const inFlight = pending.get(locale)
    if (inFlight) return inFlight

    const request = publicApi
      .resume(locale)
      .then((resume) => {
        resumes.value[locale] = resume
        delete errors.value[locale]
      })
      .catch((error: unknown) => {
        errors.value[locale] =
          error instanceof ApiError ? error : new ApiError(0, 'generic', String(error))
      })
      .finally(() => pending.delete(locale))
    pending.set(locale, request)
    return request
  }

  return { resumes, errors, load }
})

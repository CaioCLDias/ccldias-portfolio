import { useI18n } from 'vue-i18n'

import { ApiError } from '@/api'

/** Maps an API error code to a translated message; unknown codes get a generic one. */
export function useErrorMessage() {
  const { t, te } = useI18n()

  return (error: unknown): string => {
    const code = error instanceof ApiError ? error.code : 'generic'
    const key = `errors.${code}`
    return te(key) ? t(key) : t('errors.generic')
  }
}

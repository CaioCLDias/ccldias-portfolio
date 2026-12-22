import { computed } from 'vue'
import { useI18n } from 'vue-i18n'

import type { Locale } from '@/api/types'
import { persistLocale } from '@/i18n'

export function useLocale() {
  const { locale } = useI18n({ useScope: 'global' })

  const current = computed<Locale>(() => locale.value as Locale)

  function setLocale(next: Locale): void {
    locale.value = next
    persistLocale(next)
  }

  return { locale: current, setLocale }
}

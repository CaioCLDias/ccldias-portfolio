import { computed, ref, watch } from 'vue'

import { usePortfolioStore } from '@/stores/portfolio'

import { useLocale } from './useLocale'

/** The resume in the current language, reloaded when the language changes. */
export function useResume() {
  const store = usePortfolioStore()
  const { locale } = useLocale()
  const loading = ref(false)

  async function load(force = false): Promise<void> {
    loading.value = true
    await store.load(locale.value, force)
    loading.value = false
  }

  watch(locale, () => void load(), { immediate: true })

  return {
    resume: computed(() => store.resumes[locale.value]),
    error: computed(() => store.errors[locale.value]),
    loading,
    reload: () => load(true),
  }
}

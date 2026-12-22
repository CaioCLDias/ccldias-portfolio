import type { Locale } from '@/api/types'

export const SUPPORTED_LOCALES: readonly Locale[] = ['pt', 'en']
export const DEFAULT_LOCALE: Locale = 'pt'
export const LOCALE_STORAGE_KEY = 'locale'

export const isLocale = (value: unknown): value is Locale =>
  typeof value === 'string' && (SUPPORTED_LOCALES as readonly string[]).includes(value)

/** Saved choice first, then the browser's languages ("pt-BR" → "pt"), then Portuguese. */
export function detectLocale(saved: string | null, browserLanguages: readonly string[]): Locale {
  if (isLocale(saved)) return saved
  for (const language of browserLanguages) {
    const base = language.toLowerCase().split('-')[0]
    if (isLocale(base)) return base
  }
  return DEFAULT_LOCALE
}

export const htmlLang = (locale: Locale): string => (locale === 'pt' ? 'pt-BR' : 'en')

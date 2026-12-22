import { createI18n } from 'vue-i18n'
import type { Router } from 'vue-router'

import type { Locale } from '@/api/types'

import en, { type Messages } from './locales/en'
import pt from './locales/pt'
import { DEFAULT_LOCALE, detectLocale, htmlLang, isLocale, LOCALE_STORAGE_KEY } from './locale'

export function createAppI18n(locale: Locale = DEFAULT_LOCALE) {
  return createI18n<[Messages], Locale, false>({
    legacy: false,
    locale,
    fallbackLocale: DEFAULT_LOCALE,
    messages: { pt, en },
  })
}

export function initialLocale(): Locale {
  let saved: string | null = null
  try {
    saved = localStorage.getItem(LOCALE_STORAGE_KEY)
  } catch {
    // Storage can be blocked (privacy mode); fall back to the browser language.
  }
  return detectLocale(saved, navigator.languages)
}

export function persistLocale(locale: Locale): void {
  document.documentElement.lang = htmlLang(locale)
  try {
    localStorage.setItem(LOCALE_STORAGE_KEY, locale)
  } catch {
    // Not critical: the choice simply is not remembered.
  }
}

/** Links like `/resume?lang=en` (the chat gives them) switch the site language. */
export function followLocaleQuery(router: Router, i18n: ReturnType<typeof createAppI18n>): void {
  router.beforeEach((to) => {
    const lang = to.query.lang
    if (isLocale(lang) && i18n.global.locale.value !== lang) {
      i18n.global.locale.value = lang
      persistLocale(lang)
    }
  })
}

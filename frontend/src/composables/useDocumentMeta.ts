import { watchEffect } from 'vue'

import { htmlLang } from '@/i18n/locale'

import { useLocale } from './useLocale'

export interface DocumentMeta {
  title?: string
  description?: string
}

const SITE_NAME = 'Caio Dias'

function setMeta(attribute: 'name' | 'property', key: string, content: string): void {
  let element = document.head.querySelector<HTMLMetaElement>(`meta[${attribute}="${key}"]`)
  if (!element) {
    element = document.createElement('meta')
    element.setAttribute(attribute, key)
    document.head.appendChild(element)
  }
  element.content = content
}

/** Title, description and Open Graph tags for the current page and language. */
export function useDocumentMeta(source: () => DocumentMeta): void {
  const { locale } = useLocale()

  watchEffect(() => {
    const { title, description } = source()
    const fullTitle = title ? `${title} · ${SITE_NAME}` : SITE_NAME
    document.title = fullTitle
    setMeta('property', 'og:title', fullTitle)
    setMeta('property', 'og:type', 'website')
    setMeta('property', 'og:locale', htmlLang(locale.value).replace('-', '_'))
    if (description) {
      setMeta('name', 'description', description)
      setMeta('property', 'og:description', description)
    }
  })
}

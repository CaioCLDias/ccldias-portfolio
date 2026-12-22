import { describe, expect, it } from 'vitest'

import { detectLocale, htmlLang } from '@/i18n/locale'
import en from '@/i18n/locales/en'
import pt from '@/i18n/locales/pt'

describe('detectLocale', () => {
  it.each([
    ['en', ['pt-BR'], 'en'],
    [null, ['en-US', 'pt-BR'], 'en'],
    [null, ['pt-BR'], 'pt'],
    [null, ['fr-FR', 'de'], 'pt'],
    ['xx', [], 'pt'],
  ] as const)('saved=%s browser=%j → %s', (saved, languages, expected) => {
    expect(detectLocale(saved, languages)).toBe(expected)
  })

  it('maps to the html lang attribute', () => {
    expect(htmlLang('pt')).toBe('pt-BR')
    expect(htmlLang('en')).toBe('en')
  })
})

function keys(value: object, prefix = ''): string[] {
  return Object.entries(value).flatMap(([key, child]) =>
    typeof child === 'object' && child !== null ? keys(child, `${prefix}${key}.`) : [`${prefix}${key}`],
  )
}

it('pt and en define the same messages', () => {
  expect(keys(pt).sort()).toEqual(keys(en).sort())
})

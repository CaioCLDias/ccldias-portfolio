import type {
  ContentItem,
  ContentWrite,
  EntityFields,
  FieldValue,
  Locale,
  Translation,
} from '@/api/types'
import { SUPPORTED_LOCALES } from '@/i18n/locale'

import type { FieldDef, ResourceDef } from './resources'

export type LocalizedTexts = Record<Locale, Record<string, string>>

export interface EditorState {
  fields: EntityFields
  texts: LocalizedTexts
}

function defaultValue(field: FieldDef): FieldValue {
  switch (field.kind) {
    case 'number':
      return 0
    case 'boolean':
      return false
    case 'list':
      return []
    case 'select':
      return field.options?.[0] ?? ''
    default:
      return field.required ? '' : null
  }
}

/** Form state for a new item (no `item`) or a copy of an existing one. */
export function toEditorState(resource: ResourceDef, item?: ContentItem): EditorState {
  const fields: EntityFields = {}
  for (const field of resource.fields) {
    const value = item?.fields[field.name]
    fields[field.name] = Array.isArray(value) ? [...value] : (value ?? defaultValue(field))
  }
  const texts = { pt: {}, en: {} } as LocalizedTexts
  for (const locale of SUPPORTED_LOCALES) {
    for (const text of resource.texts) {
      texts[locale][text.name] = translationFor(item, locale, text.name)?.value ?? ''
    }
  }
  return { fields, texts }
}

export function translationFor(
  item: ContentItem | undefined,
  locale: Locale,
  field: string,
): Translation | undefined {
  return item?.translations.find((t) => t.locale === locale && t.field === field)
}

/** Optional inputs left blank mean "no value" to the API, never an empty string. */
export function normalizeFields(resource: ResourceDef, fields: EntityFields): EntityFields {
  const normalized: EntityFields = {}
  for (const field of resource.fields) {
    const value = fields[field.name] ?? null
    if (field.kind === 'list' && Array.isArray(value)) {
      normalized[field.name] = value.map((entry) => entry.trim()).filter(Boolean)
    } else if (typeof value === 'string' && value.trim() === '' && !field.required) {
      normalized[field.name] = null
    } else if (field.kind === 'number') {
      normalized[field.name] = Number(value ?? 0)
    } else {
      normalized[field.name] = typeof value === 'string' ? value.trim() : value
    }
  }
  return normalized
}

function changedTexts(
  before: Record<string, string>,
  after: Record<string, string>,
): Record<string, string> {
  return Object.fromEntries(
    Object.entries(after).filter(([name, value]) => value.trim() !== (before[name] ?? '').trim()),
  )
}

function clearedTexts(before: Record<string, string>, after: Record<string, string>): string[] {
  return Object.keys(after).filter((name) => !(after[name] ?? "").trim() && (before[name] ?? '').trim())
}

/**
 * The API stores the texts of one request as human-written in `locale` and machine-translates
 * them into the other language. So only edited texts are sent, one request per edited language:
 * an untouched machine translation stays a machine translation, and a human one is never replaced.
 *
 * Emptying a text asks for it to be translated again: the API removes it, and the other
 * language's text is sent too so it is translated into the emptied one. Writes that empty a
 * text go first, so the removal never lands after the new translation.
 */
export function planWrites(
  resource: ResourceDef,
  initial: EditorState,
  current: EditorState,
): ContentWrite[] {
  const fields = normalizeFields(resource, current.fields)
  const texts = Object.fromEntries(
    SUPPORTED_LOCALES.map((locale) => [
      locale,
      changedTexts(initial.texts[locale], current.texts[locale]),
    ]),
  ) as LocalizedTexts

  for (const locale of SUPPORTED_LOCALES) {
    const source = SUPPORTED_LOCALES.find((other) => other !== locale)!
    for (const name of clearedTexts(initial.texts[locale], current.texts[locale])) {
      const value = current.texts[source][name]?.trim()
      if (value && !(name in texts[source])) texts[source][name] = value
    }
  }

  const writes = SUPPORTED_LOCALES.map((locale) => ({ fields, locale, texts: texts[locale] }))
    .filter((write) => Object.keys(write.texts).length > 0)
    .sort((a, b) => Number(hasCleared(b.texts)) - Number(hasCleared(a.texts)))

  return writes.length > 0 ? writes : [{ fields, locale: 'pt', texts: {} }]
}

function hasCleared(texts: Record<string, string>): boolean {
  return Object.values(texts).some((value) => !value.trim())
}

export function itemLabel(resource: ResourceDef, item: ContentItem, locale: Locale): string {
  const parts = resource.label
    .map((name) => {
      const field = item.fields[name]
      if (typeof field === 'string' && field) return field
      return translationFor(item, locale, name)?.value ?? translationFor(item, 'pt', name)?.value
    })
    .filter((part): part is string => Boolean(part))
  return parts.join(' — ') || `#${item.id}`
}

export const pendingReviews = (item: ContentItem): number =>
  item.translations.filter((t) => t.source === 'machine' && !t.reviewed).length

/**
 * Field names from a 422 `details.fields` list: `loc: ["body", "fields", "slug"]` → "slug";
 * a rule over the whole object (`["body", "fields"]`) is reported under "fields".
 */
export function invalidFields(details: Record<string, unknown>): Map<string, string> {
  const result = new Map<string, string>()
  const entries = Array.isArray(details.fields) ? details.fields : []
  for (const entry of entries as { loc?: unknown[]; msg?: string }[]) {
    const loc = entry.loc ?? []
    const section = loc.findIndex((part) => part === 'fields' || part === 'texts')
    const name = section >= 0 ? (loc[section + 1] ?? loc[section]) : loc.at(-1)
    if (typeof name === 'string') result.set(name, entry.msg ?? '')
  }
  return result
}

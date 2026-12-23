import { describe, expect, it } from 'vitest'

import {
  invalidFields,
  itemLabel,
  normalizeFields,
  pendingReviews,
  planWrites,
  toEditorState,
} from '@/admin/editor'
import { findResource } from '@/admin/resources'
import type { ContentItem, Translation } from '@/api/types'

const projects = findResource('projects')!

const translation = (overrides: Partial<Translation>): Translation => ({
  id: 1,
  locale: 'pt',
  field: 'description',
  value: 'Plataforma',
  source: 'human',
  reviewed: true,
  updated_at: null,
  ...overrides,
})

const item: ContentItem = {
  id: 7,
  fields: { slug: 'olla', name: 'Olla', kind: 'work', url: null, repository_url: null, technologies: ['Vue'], featured: true, sort_order: 2 },
  translations: [
    translation({ id: 1 }),
    translation({ id: 2, locale: 'en', value: 'Platform', source: 'machine', reviewed: false }),
  ],
}

describe('toEditorState', () => {
  it('starts a new item with defaults and empty texts in both languages', () => {
    const state = toEditorState(projects)

    expect(state.fields).toMatchObject({ kind: 'personal', featured: false, technologies: [], url: null, name: '' })
    expect(state.texts).toEqual({ pt: { description: '', details: '' }, en: { description: '', details: '' } })
  })

  it('copies fields and translations of an existing item', () => {
    const state = toEditorState(projects, item)

    expect(state.fields.technologies).toEqual(['Vue'])
    expect(state.fields.technologies).not.toBe(item.fields.technologies)
    expect(state.texts.en.description).toBe('Platform')
  })
})

describe('planWrites', () => {
  it('sends only the edited language, so untouched machine text stays machine text', () => {
    const initial = toEditorState(projects, item)
    const current = toEditorState(projects, item)
    current.texts.pt.description = 'Plataforma de chat'

    expect(planWrites(projects, initial, current)).toEqual([
      expect.objectContaining({ locale: 'pt', texts: { description: 'Plataforma de chat' } }),
    ])
  })

  it('sends one write per edited language', () => {
    const initial = toEditorState(projects, item)
    const current = toEditorState(projects, item)
    current.texts.pt.details = 'Detalhes'
    current.texts.en.description = 'Chat platform'

    expect(planWrites(projects, initial, current).map((w) => [w.locale, w.texts])).toEqual([
      ['pt', { details: 'Detalhes' }],
      ['en', { description: 'Chat platform' }],
    ])
  })

  it('emptying a text removes it and sends the other language to translate it again', () => {
    const initial = toEditorState(projects, item)
    const current = toEditorState(projects, item)
    current.texts.en.description = '  '

    expect(planWrites(projects, initial, current).map((w) => [w.locale, w.texts])).toEqual([
      ['en', { description: '  ' }],
      ['pt', { description: 'Plataforma' }],
    ])
  })

  it('keeps an edited source text when the other language is emptied', () => {
    const initial = toEditorState(projects, item)
    const current = toEditorState(projects, item)
    current.texts.pt.description = 'Plataforma de chat'
    current.texts.en.description = ''

    expect(planWrites(projects, initial, current).map((w) => [w.locale, w.texts])).toEqual([
      ['en', { description: '' }],
      ['pt', { description: 'Plataforma de chat' }],
    ])
  })

  it('sends the other language again while a translation is still empty', () => {
    const empty: ContentItem = { ...item, translations: [translation({ id: 1 })] }
    const initial = toEditorState(projects, empty)
    const current = toEditorState(projects, empty)
    current.fields.name = 'Olla 2'

    expect(planWrites(projects, initial, current).map((w) => [w.locale, w.texts])).toEqual([
      ['pt', { description: 'Plataforma' }],
    ])
  })

  it('still saves fields when no text changed', () => {
    const initial = toEditorState(projects, item)
    const current = toEditorState(projects, item)
    current.fields.name = '  Olla 2 '

    const [write, ...rest] = planWrites(projects, initial, current)
    expect(rest).toEqual([])
    expect(write).toMatchObject({ locale: 'pt', texts: {}, fields: { name: 'Olla 2' } })
  })
})

describe('normalizeFields', () => {
  it('turns blank optional values into null and cleans lists and numbers', () => {
    const fields = normalizeFields(projects, {
      ...item.fields,
      url: '  ',
      technologies: [' Vue ', '', 'Vite'],
      sort_order: '3' as unknown as number,
    })

    expect(fields).toMatchObject({ url: null, technologies: ['Vue', 'Vite'], sort_order: 3 })
  })
})

describe('labels and review counts', () => {
  it('labels items from fields or texts', () => {
    expect(itemLabel(projects, item, 'en')).toBe('Olla')
    const experience = findResource('experiences')!
    const job: ContentItem = {
      id: 3,
      fields: { company: 'Acme' },
      translations: [translation({ field: 'title', value: 'Engenheiro' })],
    }
    expect(itemLabel(experience, job, 'en')).toBe('Engenheiro — Acme')
  })

  it('counts unreviewed machine translations', () => {
    expect(pendingReviews(item)).toBe(1)
  })
})

describe('invalidFields', () => {
  it('maps API validation locations to field names', () => {
    const errors = invalidFields({
      fields: [
        { loc: ['body', 'fields', 'slug'], msg: 'bad slug' },
        { loc: ['body', 'fields', 'technologies', 0], msg: 'too long' },
        { loc: ['body', 'fields'], msg: 'end before start' },
      ],
    })

    expect(Object.fromEntries(errors)).toEqual({
      slug: 'bad slug',
      technologies: 'too long',
      fields: 'end before start',
    })
  })
})

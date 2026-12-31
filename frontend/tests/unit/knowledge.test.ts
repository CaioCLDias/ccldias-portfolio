import { flushPromises } from '@vue/test-utils'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import KnowledgePublication from '@/admin/components/KnowledgePublication.vue'
import ReferencePicker from '@/admin/components/ReferencePicker.vue'
import { findResource } from '@/admin/resources'
import DenyTermsPage from '@/admin/views/DenyTermsPage.vue'
import ResourceListPage from '@/admin/views/ResourceListPage.vue'
import { adminApi, knowledgeApi } from '@/api'
import { ApiError } from '@/api/errors'
import type { ContentItem, PublicationReview } from '@/api/types'
import type { HttpClient } from '@/api/http'
import { createKnowledgeApi } from '@/api/knowledge'

import { mountWithPlugins } from './helpers'

const review = (overrides: Partial<PublicationReview> = {}): PublicationReview => ({
  entry_id: 1,
  status: 'draft',
  visible: false,
  findings: [],
  ...overrides,
})

const entry = (id: number, title: string): ContentItem => ({
  id,
  fields: { slug: `case-${id}` },
  translations: [
    {
      id,
      locale: 'en',
      field: 'title',
      value: title,
      source: 'human',
      reviewed: false,
      updated_at: null,
    },
  ],
})

describe('createKnowledgeApi', () => {
  it('calls the admin knowledge endpoints', async () => {
    const request = vi.fn().mockResolvedValue(undefined)
    const api = createKnowledgeApi({ request, stream: vi.fn() } as unknown as HttpClient)

    await api.publish(3)
    await api.unpublish(3)
    await api.reviews()
    await api.addDenyTerm({ term: 'Acme', match_case: false, note: null })
    await api.removeDenyTerm(7)

    expect(request.mock.calls).toEqual([
      ['POST', '/admin/knowledge/3/publish'],
      ['POST', '/admin/knowledge/3/unpublish'],
      ['GET', '/admin/knowledge-reviews'],
      ['POST', '/admin/knowledge-deny-terms', { body: { term: 'Acme', match_case: false, note: null } }],
      ['DELETE', '/admin/knowledge-deny-terms/7'],
    ])
  })
})

describe('KnowledgePublication', () => {
  beforeEach(() => vi.restoreAllMocks())

  it('publishes a clean draft', async () => {
    vi.spyOn(knowledgeApi, 'review').mockResolvedValue(review())
    const publish = vi
      .spyOn(knowledgeApi, 'publish')
      .mockResolvedValue(review({ status: 'published', visible: true }))
    const { wrapper } = mountWithPlugins(KnowledgePublication, { props: { entryId: 1, revision: 0 } })
    await flushPromises()
    expect(wrapper.get('[data-testid=publication-state]').text()).toBe('Draft')
    expect(wrapper.text()).toContain('Nothing to fix')

    await wrapper.get('button').trigger('click')
    await flushPromises()

    expect(publish).toHaveBeenCalledWith(1)
    expect(wrapper.get('[data-testid=publication-state]').text()).toBe('Published')
    expect(wrapper.get('button').text()).toBe('Unpublish')
  })

  it('shows what blocks publication, per field and language', async () => {
    vi.spyOn(knowledgeApi, 'review').mockResolvedValue(review())
    vi.spyOn(knowledgeApi, 'publish').mockRejectedValue(
      new ApiError(422, 'knowledge_blocked', 'Blocked.', {
        findings: [
          { field: 'context', reason: 'denied_term', locale: 'pt', match: 'Acme' },
          { field: 'approach', reason: 'secret', locale: 'en', match: 'url' },
        ],
      }),
    )
    const { wrapper } = mountWithPlugins(KnowledgePublication, { props: { entryId: 1, revision: 0 } })
    await flushPromises()

    await wrapper.get('button').trigger('click')
    await flushPromises()

    expect(wrapper.get('[role=alert]').text()).toContain('things to fix')
    const items = wrapper.findAll('li').map((li) => li.text())
    expect(items).toEqual([
      'Context (Português): denied term — Acme',
      'What I did (English): looks like sensitive data — url',
    ])
  })

  it('warns when a published entry is hidden by a finding', async () => {
    vi.spyOn(knowledgeApi, 'review').mockResolvedValue(
      review({
        status: 'published',
        findings: [{ field: 'techniques', reason: 'missing', locale: null, match: null }],
      }),
    )
    const { wrapper } = mountWithPlugins(KnowledgePublication, { props: { entryId: 1, revision: 0 } })
    await flushPromises()

    expect(wrapper.get('[data-testid=publication-state]').text()).toBe('Hidden: review it')
    expect(wrapper.get('li').text()).toBe('Techniques: missing')
  })

  it('checks again after the entry is saved', async () => {
    const load = vi.spyOn(knowledgeApi, 'review').mockResolvedValue(review())
    const { wrapper } = mountWithPlugins(KnowledgePublication, { props: { entryId: 1, revision: 0 } })
    await flushPromises()

    await wrapper.setProps({ revision: 1 })
    await flushPromises()

    expect(load).toHaveBeenCalledTimes(2)
  })
})

describe('knowledge list', () => {
  beforeEach(() => vi.restoreAllMocks())

  it('shows each entry with its publication state', async () => {
    vi.spyOn(adminApi, 'list').mockResolvedValue([entry(1, 'Graceful deploys'), entry(2, 'Idempotent payments')])
    vi.spyOn(knowledgeApi, 'reviews').mockResolvedValue([
      review({ entry_id: 1, status: 'published', visible: true }),
      review({ entry_id: 2 }),
    ])
    const { wrapper } = mountWithPlugins(ResourceListPage, {
      props: { resource: findResource('knowledge')! },
      global: { stubs: { RouterLink: { template: '<a><slot /></a>' } } },
    })
    await flushPromises()

    const rows = wrapper.findAll('li').map((li) => li.text())
    expect(rows[0]).toContain('Graceful deploys')
    expect(rows[0]).toContain('Published')
    expect(rows[1]).toContain('Draft')
  })

  it('does not ask for reviews on other resources', async () => {
    vi.spyOn(adminApi, 'list').mockResolvedValue([])
    const reviews = vi.spyOn(knowledgeApi, 'reviews')
    mountWithPlugins(ResourceListPage, {
      props: { resource: findResource('projects')! },
      global: { stubs: { RouterLink: { template: '<a><slot /></a>' } } },
    })
    await flushPromises()

    expect(reviews).not.toHaveBeenCalled()
  })
})

describe('ReferencePicker', () => {
  beforeEach(() => vi.restoreAllMocks())

  it('lists the source items and stores the chosen id, or null for none', async () => {
    vi.spyOn(adminApi, 'list').mockResolvedValue([
      { id: 4, fields: { company: 'Acme' }, translations: [] },
    ])
    const updates: (number | null)[] = []
    const { wrapper } = mountWithPlugins(ReferencePicker, {
      props: {
        id: 'field-experience_id',
        source: 'experiences',
        modelValue: null,
        'onUpdate:modelValue': (value: number | null) => updates.push(value),
      },
    })
    await flushPromises()

    const options = wrapper.findAll('option').map((o) => o.text())
    expect(options).toEqual(['None (generic place)', 'Acme'])
    await wrapper.get('select').setValue('4')
    expect(updates).toEqual([4])
  })
})

describe('DenyTermsPage', () => {
  beforeEach(() => vi.restoreAllMocks())

  it('adds a term and lists it', async () => {
    const list = vi
      .spyOn(knowledgeApi, 'denyTerms')
      .mockResolvedValueOnce([])
      .mockResolvedValueOnce([{ id: 1, term: 'Acme', match_case: true, note: 'client' }])
    const add = vi
      .spyOn(knowledgeApi, 'addDenyTerm')
      .mockResolvedValue({ id: 1, term: 'Acme', match_case: true, note: 'client' })
    const { wrapper } = mountWithPlugins(DenyTermsPage)
    await flushPromises()
    expect(wrapper.text()).toContain('No terms yet.')

    await wrapper.get('#deny-term').setValue('Acme')
    await wrapper.get('#deny-note').setValue('client')
    await wrapper.get('input[type=checkbox]').setValue(true)
    await wrapper.get('form').trigger('submit')
    await flushPromises()

    expect(add).toHaveBeenCalledWith({ term: 'Acme', match_case: true, note: 'client' })
    expect(list).toHaveBeenCalledTimes(2)
    expect(wrapper.get('li').text()).toContain('Acme')
    expect(wrapper.get('li').text()).toContain('client')
  })

  it('removes a term after confirmation', async () => {
    vi.spyOn(knowledgeApi, 'denyTerms').mockResolvedValue([
      { id: 1, term: 'Acme', match_case: false, note: null },
    ])
    const remove = vi.spyOn(knowledgeApi, 'removeDenyTerm').mockResolvedValue()
    vi.spyOn(window, 'confirm').mockReturnValue(true)
    const { wrapper } = mountWithPlugins(DenyTermsPage)
    await flushPromises()

    await wrapper.get('li button').trigger('click')
    await flushPromises()

    expect(remove).toHaveBeenCalledWith(1)
    expect(wrapper.text()).toContain('No terms yet.')
  })
})

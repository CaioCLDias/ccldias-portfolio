import { flushPromises } from '@vue/test-utils'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import ChatQuestionsPage from '@/admin/views/ChatQuestionsPage.vue'
import { chatQuestionsApi } from '@/api'
import { createChatQuestionsApi } from '@/api/chatQuestions'
import type { HttpClient } from '@/api/http'
import type { AskedQuestion } from '@/api/types'

import { mountWithPlugins } from './helpers'

const asked = (id: number, overrides: Partial<AskedQuestion> = {}): AskedQuestion => ({
  id,
  created_at: '2026-12-23T12:00:00Z',
  locale: 'pt',
  mode: 'interview',
  question: `Question ${id}?`,
  answer: `Answer ${id}.`,
  outcome: 'answered',
  decline_reason: null,
  tools: ['get_project'],
  latency_ms: 1200,
  rating: null,
  flagged: false,
  ...overrides,
})

describe('ChatQuestionsPage', () => {
  beforeEach(() => vi.restoreAllMocks())

  it('lists the questions with their persona, outcome and answer', async () => {
    vi.spyOn(chatQuestionsApi, 'list').mockResolvedValue({ items: [asked(1)], total: 1 })
    const { wrapper } = mountWithPlugins(ChatQuestionsPage)
    await flushPromises()

    const row = wrapper.get('li')
    expect(row.text()).toContain('Question 1?')
    expect(row.text()).toContain('Lua')
    expect(row.text()).toContain('Answered')
    expect(row.get('details').text()).toContain('Answer 1.')
    expect(wrapper.text()).toContain('1 question')
  })

  it('shows how the visitor rated the answer', async () => {
    vi.spyOn(chatQuestionsApi, 'list').mockResolvedValue({ items: [asked(1, { rating: 'down' })], total: 1 })
    const { wrapper } = mountWithPlugins(ChatQuestionsPage)
    await flushPromises()

    expect(wrapper.get('li').text()).toContain('Not helpful')
  })

  it('marks answers that contain a denied term', async () => {
    vi.spyOn(chatQuestionsApi, 'list').mockResolvedValue({
      items: [asked(1, { flagged: true }), asked(2)],
      total: 2,
    })
    const { wrapper } = mountWithPlugins(ChatQuestionsPage)
    await flushPromises()

    const [flagged, clean] = wrapper.findAll('li')
    expect(flagged!.text()).toContain('Denied term')
    expect(clean!.text()).not.toContain('Denied term')
  })

  it('can show only the flagged answers', async () => {
    const list = vi.spyOn(chatQuestionsApi, 'list').mockResolvedValue({ items: [], total: 0 })
    const { wrapper } = mountWithPlugins(ChatQuestionsPage)
    await flushPromises()

    await wrapper.get('input[type=checkbox]').setValue(true)
    await flushPromises()

    expect(list).toHaveBeenLastCalledWith(expect.objectContaining({ flagged: true, offset: 0 }))
  })

  it('reloads from the start when a filter changes', async () => {
    const list = vi.spyOn(chatQuestionsApi, 'list').mockResolvedValue({ items: [], total: 0 })
    const { wrapper } = mountWithPlugins(ChatQuestionsPage)
    await flushPromises()

    const [outcome, persona, rating] = wrapper.findAll('select')
    await outcome!.setValue('declined')
    await persona!.setValue('normal')
    await rating!.setValue('down')
    await flushPromises()

    expect(list).toHaveBeenLastCalledWith({ outcome: 'declined', mode: 'normal', rating: 'down', flagged: undefined, limit: 50, offset: 0 })
    expect(wrapper.text()).toContain('No questions match these filters.')
  })

  it('loads the next page after the ones already shown', async () => {
    const list = vi
      .spyOn(chatQuestionsApi, 'list')
      .mockResolvedValueOnce({ items: [asked(1)], total: 2 })
      .mockResolvedValueOnce({ items: [asked(2)], total: 2 })
    const { wrapper } = mountWithPlugins(ChatQuestionsPage)
    await flushPromises()

    await wrapper.get('button').trigger('click')
    await flushPromises()

    expect(list).toHaveBeenLastCalledWith({ outcome: undefined, mode: undefined, rating: undefined, flagged: undefined, limit: 50, offset: 1 })
    expect(wrapper.findAll('li').map((li) => li.find('p').text())).toEqual(['Question 1?', 'Question 2?'])
    expect(wrapper.find('button').exists()).toBe(false)
  })
})

describe('createChatQuestionsApi', () => {
  it('sends the flagged filter only when it is set', async () => {
    const request = vi.fn().mockResolvedValue({ items: [], total: 0 })
    const api = createChatQuestionsApi({ request, stream: vi.fn() } as unknown as HttpClient)

    await api.list({ flagged: true, limit: 10 })
    await api.list({ limit: 10 })

    expect(request.mock.calls).toEqual([
      ['GET', '/admin/chat-questions', { query: { flagged: 'true', limit: 10 } }],
      ['GET', '/admin/chat-questions', { query: { flagged: undefined, limit: 10 } }],
    ])
  })
})

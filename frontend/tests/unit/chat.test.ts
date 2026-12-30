import { flushPromises } from '@vue/test-utils'
import { describe, expect, it, vi } from 'vitest'
import { createMemoryHistory, createRouter } from 'vue-router'

import { createChatApi, type ChatApi } from '@/api/chat'
import { ApiError } from '@/api/errors'
import { createHttpClient, type HttpClient } from '@/api/http'
import { readSse } from '@/api/sse'
import type { ChatRating, ChatRequest, ChatStreamEvent } from '@/api/types'
import ChatWidget from '@/components/ChatWidget.vue'
import ChatLauncher from '@/components/chat/ChatLauncher.vue'
import { useChat } from '@/composables/useChat'
import { createAppI18n, followLocaleQuery } from '@/i18n'
import { useChatStore } from '@/stores/chat'

import { mountWithPlugins } from './helpers'

function streamOf(...chunks: string[]): ReadableStream<Uint8Array> {
  const encoder = new TextEncoder()
  return new ReadableStream({
    start(controller) {
      chunks.forEach((chunk) => controller.enqueue(encoder.encode(chunk)))
      controller.close()
    },
  })
}

async function collect<T>(iterable: AsyncIterable<T>): Promise<T[]> {
  const items: T[] = []
  for await (const item of iterable) items.push(item)
  return items
}

const EN = { locale: 'en', mode: 'normal' } as const

type DoneEvent = Extract<ChatStreamEvent, { type: 'done' }>

const done = (overrides: Partial<DoneEvent> = {}): DoneEvent => ({
  type: 'done',
  finish: 'answered',
  decline_reason: null,
  sources: [],
  feedback_token: null,
  ...overrides,
})

/** A ChatApi that replays fixed events, or fails, and records what it was asked and rated. */
function fakeApi(events: ChatStreamEvent[] = [], error?: Error, rateError?: Error) {
  const requests: ChatRequest[] = []
  const ratings: [string, ChatRating | null][] = []
  const api: ChatApi = {
    async *ask(request, _lang, signal) {
      requests.push(request)
      for (const event of events) {
        await Promise.resolve()
        if (signal?.aborted) throw new DOMException('Aborted', 'AbortError')
        yield event
      }
      if (error) throw error
    },
    async rate(token, rating) {
      ratings.push([token, rating])
      if (rateError) throw rateError
    },
  }
  return { api, requests, ratings }
}

describe('readSse', () => {
  it('parses events split across chunks, CRLF and multi-line data', async () => {
    const stream = streamOf('event: delta\r\ndata: {"te', 'xt":"Hi"}\r\n\r\n', 'data: a\ndata: b\n\n: comment\n\n')

    expect(await collect(readSse(stream))).toEqual([
      { event: 'delta', data: '{"text":"Hi"}' },
      { event: 'message', data: 'a\nb' },
    ])
  })
})

describe('createChatApi', () => {
  const httpWith = (stream: ReadableStream<Uint8Array>) => {
    const http = { request: vi.fn(), stream: vi.fn().mockResolvedValue(stream) }
    return http as unknown as HttpClient & { stream: ReturnType<typeof vi.fn> }
  }

  it('posts the question with the language and yields typed events', async () => {
    const http = httpWith(
      streamOf(
        'event: delta\ndata: {"text":"Olla "}\n\n',
        'event: done\ndata: {"finish":"answered","decline_reason":null,"sources":[],"feedback_token":null}\n\n',
      ),
    )

    const events = await collect(createChatApi(http).ask({ question: 'Q?', history: [], mode: 'normal' }, 'en'))

    expect(events).toEqual([{ type: 'delta', text: 'Olla ' }, done()])
    expect(http.stream).toHaveBeenCalledWith('/chat', {
      query: { lang: 'en' },
      body: { question: 'Q?', history: [], mode: 'normal' },
      signal: undefined,
    })
  })

  it('rates an answer by its feedback token', async () => {
    const http = httpWith(streamOf())

    await createChatApi(http).rate('tok-1', 'up')

    expect(http.request).toHaveBeenCalledWith('POST', '/chat/feedback', {
      body: { feedback_token: 'tok-1', rating: 'up' },
    })
  })

  it('throws an error event as an ApiError', async () => {
    const http = httpWith(
      streamOf('event: error\ndata: {"code":"chat_failed","message":"Down","details":{}}\n\n'),
    )

    const error = await collect(createChatApi(http).ask({ question: 'Q?', history: [], mode: 'normal' }, 'pt')).catch(
      (e: unknown) => e,
    )

    expect(error).toBeInstanceOf(ApiError)
    expect((error as ApiError).code).toBe('chat_failed')
  })

  it('turns an error response before the stream into an ApiError', async () => {
    const envelope = { error: { code: 'rate_limited', message: 'Slow down' } }
    const response = new Response(JSON.stringify(envelope), {
      status: 429,
      headers: { 'content-type': 'application/json' },
    })
    const http = createHttpClient('/api/v1', vi.fn().mockResolvedValue(response), () => undefined)

    const error = await http.stream('/chat', { body: {} }).catch((e: unknown) => e)

    expect(error).toMatchObject({ status: 429, code: 'rate_limited' })
  })
})

describe('useChat', () => {
  it('streams the answer into the conversation', async () => {
    const source = { kind: 'project', label: 'Olla Chat', ref: 'olla-chat' } as const
    const { api } = fakeApi([
      { type: 'delta', text: 'Olla Chat ' },
      { type: 'delta', text: 'uses LLMs.' },
      done({ sources: [source] }),
    ])
    const chat = useChat(api)

    await chat.ask('  What is Olla Chat?  ', EN)

    const [question, answer] = chat.messages.value
    expect(question).toMatchObject({ role: 'user', text: 'What is Olla Chat?' })
    expect(answer).toMatchObject({ text: 'Olla Chat uses LLMs.', status: 'answered', sources: [source] })
    expect(chat.busy.value).toBe(false)
  })

  it('sends only answered exchanges as history', async () => {
    const answered = fakeApi([{ type: 'delta', text: 'A1' }, done()])
    const chat = useChat(answered.api)
    await chat.ask('Q1', EN)
    chat.messages.value.push(
      { id: 90, role: 'user', text: 'Bad', status: 'answered', sources: [], mode: 'normal' },
      { id: 91, role: 'assistant', text: 'No.', status: 'declined', sources: [], mode: 'normal' },
    )

    const next = fakeApi([done()])
    const followUp = useChat(next.api)
    followUp.messages.value = chat.messages.value
    await followUp.ask('Q2', EN)

    expect(next.requests[0]!.history).toEqual([
      { role: 'user', content: 'Q1' },
      { role: 'assistant', content: 'A1' },
    ])
  })

  it('ignores empty and overlong questions', async () => {
    const { api, requests } = fakeApi([done()])
    const chat = useChat(api)

    await chat.ask('   ', EN)
    await chat.ask('x'.repeat(501), EN)

    expect(requests).toEqual([])
  })

  it('types the answer out and shows its sources once it is all shown', async () => {
    const source = { kind: 'project', label: 'Olla Chat', ref: 'olla-chat' } as const
    const { api } = fakeApi([{ type: 'delta', text: 'Olla Chat uses LLMs.' }, done({ sources: [source] })])
    let time = 0
    let frame: (() => void) | undefined
    const chat = useChat(api, () => ({
      charsPerSecond: 100,
      catchUpSeconds: 10,
      now: () => time,
      schedule: (callback) => {
        frame = callback
        return () => (frame = undefined)
      },
    }))
    const nextFrame = () => {
      time += 50
      frame?.()
    }

    const pending = chat.ask('What is Olla Chat?', EN)
    await flushPromises()
    nextFrame()
    expect(chat.messages.value[1]).toMatchObject({ text: 'Olla ', status: 'streaming', sources: [] })

    for (let i = 0; i < 4; i += 1) nextFrame()
    await pending
    expect(chat.messages.value[1]).toMatchObject({ text: 'Olla Chat uses LLMs.', status: 'answered', sources: [source] })
  })

  it('stops typing when the visitor stops the answer', async () => {
    const { api } = fakeApi([{ type: 'delta', text: 'A long answer' }, done()])
    const chat = useChat(api, () => ({ schedule: () => () => undefined }))

    const pending = chat.ask('Q', EN)
    await flushPromises()
    chat.stop()
    await pending

    expect(chat.messages.value[1]).toMatchObject({ text: '', status: 'stopped' })
    expect(chat.busy.value).toBe(false)
  })

  it('rates an answer, takes the rating back and undoes it when the server refuses', async () => {
    const answered = fakeApi([{ type: 'delta', text: 'A' }, done({ feedback_token: 'tok-1' })])
    const chat = useChat(answered.api)
    await chat.ask('Q', EN)
    const answer = chat.messages.value[1]!

    expect(answer.feedbackToken).toBe('tok-1')
    await chat.rate(answer, 'up')
    await chat.rate(answer, 'up')
    await chat.rate(answer, 'down')
    expect(answered.ratings).toEqual([['tok-1', 'up'], ['tok-1', null], ['tok-1', 'down']])
    expect(answer.rating).toBe('down')

    const refused = fakeApi([done({ feedback_token: 'tok-2' })], undefined, new ApiError(404, 'answer_not_found', 'No'))
    const other = useChat(refused.api)
    await other.ask('Q', EN)
    await other.rate(other.messages.value[1]!, 'up')
    expect(other.messages.value[1]!.rating).toBe(null)
  })

  it('marks a stopped answer and a failed one', async () => {
    const slow = fakeApi([{ type: 'delta', text: 'Par' }, { type: 'delta', text: 'tial' }, done()])
    const chat = useChat(slow.api)
    const pending = chat.ask('Q', EN)
    chat.stop()
    await pending
    expect(chat.messages.value[1]!.status).toBe('stopped')

    const failing = fakeApi([], new ApiError(503, 'chat_unavailable', 'Off'))
    const other = useChat(failing.api)
    await other.ask('Q', EN)
    expect(other.messages.value[1]).toMatchObject({ status: 'error' })
    expect(other.messages.value[1]!.error?.code).toBe('chat_unavailable')
  })
})

describe('ChatWidget', () => {
  it('answers a suggested question and links its sources', async () => {
    const { api, requests } = fakeApi([
      { type: 'delta', text: 'Yes, Olla Chat [Project: Olla Chat].' },
      done({ sources: [{ kind: 'project', label: 'Olla Chat', ref: 'olla-chat' }] }),
    ])
    const { wrapper } = mountWithPlugins(ChatWidget, { props: { api } })

    expect(wrapper.text()).toContain('AI-generated')
    await wrapper.findAll('button').find((b) => b.text().includes('LLMs'))!.trigger('click')
    await flushPromises()

    expect(requests[0]!.question).toBe('Has Caio built anything with LLMs?')
    expect(wrapper.get('[role="log"]').text()).toContain('Yes, Olla Chat [Project: Olla Chat].')
    expect(wrapper.get('a[href="/projects/olla-chat"]').text()).toBe('Olla Chat')
  })

  it('lets the visitor rate a finished answer', async () => {
    const { api, ratings } = fakeApi([{ type: 'delta', text: 'Yes.' }, done({ feedback_token: 'tok-9' })])
    const { wrapper } = mountWithPlugins(ChatWidget, { props: { api } })

    await wrapper.findAll('button').find((b) => b.text().includes('LLMs'))!.trigger('click')
    await flushPromises()
    const down = wrapper.get('[data-rating="down"]')
    expect(down.attributes('aria-label')).toBe('Not helpful')
    await down.trigger('click')
    await flushPromises()

    expect(ratings).toEqual([['tok-9', 'down']])
    expect(down.attributes('aria-pressed')).toBe('true')
    expect(wrapper.get('[role="log"] [role="status"]').text()).toBe('Thanks! Purrr')
  })

  it('offers no rating for an answer the server could not finish', async () => {
    const { api } = fakeApi([], new ApiError(503, 'chat_unavailable', 'Off'))
    const { wrapper } = mountWithPlugins(ChatWidget, { props: { api } })

    await wrapper.get('textarea').setValue('Hello?')
    await wrapper.get('form').trigger('submit')
    await flushPromises()

    expect(wrapper.find('[data-rating]').exists()).toBe(false)
  })

  it('sends with Enter and shows chat errors in plain words', async () => {
    const { api } = fakeApi([], new ApiError(429, 'rate_limited', 'Too many'))
    const { wrapper } = mountWithPlugins(ChatWidget, { props: { api } })

    await wrapper.get('textarea').setValue('Hello?')
    expect(wrapper.text()).toContain('6 of 500 characters')
    await wrapper.get('textarea').trigger('keydown', { key: 'Enter' })
    await flushPromises()

    expect(wrapper.text()).toContain('You have asked a lot of questions')
    expect((wrapper.get('textarea').element as HTMLTextAreaElement).value).toBe('')
  })

  it('renders answers as text, never as HTML', async () => {
    const { api } = fakeApi([{ type: 'delta', text: '<img src=x onerror=alert(1)>' }, done()])
    const { wrapper } = mountWithPlugins(ChatWidget, { props: { api } })

    await wrapper.get('textarea').setValue('Hi')
    await wrapper.get('form').trigger('submit')
    await flushPromises()

    expect(wrapper.find('[role="log"] img[src="x"]').exists()).toBe(false)
    expect(wrapper.get('[role="log"]').text()).toContain('<img src=x onerror=alert(1)>')
  })
})

describe('chat personas', () => {
  it('asks in the chosen mode and labels the answer with that cat', async () => {
    const { api, requests } = fakeApi([{ type: 'delta', text: 'Summary.' }, done()])
    const { wrapper } = mountWithPlugins(ChatWidget, { props: { api } })

    expect(wrapper.text()).toContain("I'm Aurora")
    await wrapper.findAll('button').find((b) => b.text() === 'Lua')!.trigger('click')
    expect(wrapper.text()).toContain("I'm Lua")
    await wrapper.get('textarea').setValue('Fit for backend?')
    await wrapper.get('form').trigger('submit')
    await flushPromises()

    expect(requests[0]!.mode).toBe('interview')
    expect(wrapper.get('[role="log"]').text()).toContain('Lua')
    expect(localStorage.getItem('chat-mode')).toBe('interview')
  })

  it('starts a new conversation', async () => {
    const { api } = fakeApi([{ type: 'delta', text: 'Hi.' }, done()])
    const { wrapper } = mountWithPlugins(ChatWidget, { props: { api } })
    await wrapper.get('textarea').setValue('Hi')
    await wrapper.get('form').trigger('submit')
    await flushPromises()

    await wrapper.findAll('button').find((b) => b.text() === 'New conversation')!.trigger('click')

    expect(wrapper.find('[role="log"]').exists()).toBe(false)
  })
})

describe('ChatLauncher', () => {
  it('opens the panel as a dialog and closes it with Escape', async () => {
    const { wrapper } = mountWithPlugins(ChatLauncher, { attachTo: document.body })

    await wrapper.get('button[aria-haspopup="dialog"]').trigger('click')
    await flushPromises()
    const dialog = wrapper.get('[role="dialog"]')
    expect(dialog.attributes('aria-modal')).toBe('true')

    await dialog.trigger('keydown', { key: 'Escape' })
    expect(wrapper.find('[role="dialog"]').exists()).toBe(false)
    wrapper.unmount()
  })

  it('hides while the inline chat is on screen', async () => {
    const { wrapper } = mountWithPlugins(ChatLauncher)
    useChatStore().inlineVisible = true
    await flushPromises()

    expect(wrapper.get('button[aria-haspopup="dialog"]').isVisible()).toBe(false)
  })
})

describe('followLocaleQuery', () => {
  it('switches the language from a ?lang= link', async () => {
    const router = createRouter({
      history: createMemoryHistory(),
      routes: [{ path: '/:any(.*)*', component: { template: '<div />' } }],
    })
    const i18n = createAppI18n('pt')
    followLocaleQuery(router, i18n)

    await router.push('/resume?lang=en')
    expect(i18n.global.locale.value).toBe('en')

    await router.push('/resume?lang=xx')
    expect(i18n.global.locale.value).toBe('en')
  })
})

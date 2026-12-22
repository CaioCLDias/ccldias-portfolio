import { flushPromises } from '@vue/test-utils'
import { describe, expect, it, vi } from 'vitest'
import { createMemoryHistory, createRouter } from 'vue-router'

import { createChatApi, type ChatApi } from '@/api/chat'
import { ApiError } from '@/api/errors'
import { createHttpClient, type HttpClient } from '@/api/http'
import { readSse } from '@/api/sse'
import type { ChatRequest, ChatStreamEvent } from '@/api/types'
import ChatWidget from '@/components/ChatWidget.vue'
import { useChat } from '@/composables/useChat'
import { createAppI18n, followLocaleQuery } from '@/i18n'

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

type DoneEvent = Extract<ChatStreamEvent, { type: 'done' }>

const done = (overrides: Partial<DoneEvent> = {}): DoneEvent => ({
  type: 'done',
  finish: 'answered',
  decline_reason: null,
  sources: [],
  ...overrides,
})

/** A ChatApi that replays fixed events, or fails, and records what it was asked. */
function fakeApi(events: ChatStreamEvent[] = [], error?: Error) {
  const requests: ChatRequest[] = []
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
  }
  return { api, requests }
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
        'event: done\ndata: {"finish":"answered","decline_reason":null,"sources":[]}\n\n',
      ),
    )

    const events = await collect(createChatApi(http).ask({ question: 'Q?', history: [] }, 'en'))

    expect(events).toEqual([{ type: 'delta', text: 'Olla ' }, done()])
    expect(http.stream).toHaveBeenCalledWith('/chat', {
      query: { lang: 'en' },
      body: { question: 'Q?', history: [] },
      signal: undefined,
    })
  })

  it('throws an error event as an ApiError', async () => {
    const http = httpWith(
      streamOf('event: error\ndata: {"code":"chat_failed","message":"Down","details":{}}\n\n'),
    )

    const error = await collect(createChatApi(http).ask({ question: 'Q?', history: [] }, 'pt')).catch(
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
    const chat = useChat(() => 'en', api)

    await chat.ask('  What is Olla Chat?  ')

    const [question, answer] = chat.messages.value
    expect(question).toMatchObject({ role: 'user', text: 'What is Olla Chat?' })
    expect(answer).toMatchObject({ text: 'Olla Chat uses LLMs.', status: 'answered', sources: [source] })
    expect(chat.busy.value).toBe(false)
  })

  it('sends only answered exchanges as history', async () => {
    const answered = fakeApi([{ type: 'delta', text: 'A1' }, done()])
    const chat = useChat(() => 'en', answered.api)
    await chat.ask('Q1')
    chat.messages.value.push(
      { id: 90, role: 'user', text: 'Bad', status: 'answered', sources: [] },
      { id: 91, role: 'assistant', text: 'No.', status: 'declined', sources: [] },
    )

    const next = fakeApi([done()])
    const followUp = useChat(() => 'en', next.api)
    followUp.messages.value = chat.messages.value
    await followUp.ask('Q2')

    expect(next.requests[0]!.history).toEqual([
      { role: 'user', content: 'Q1' },
      { role: 'assistant', content: 'A1' },
    ])
  })

  it('ignores empty and overlong questions', async () => {
    const { api, requests } = fakeApi([done()])
    const chat = useChat(() => 'en', api)

    await chat.ask('   ')
    await chat.ask('x'.repeat(501))

    expect(requests).toEqual([])
  })

  it('marks a stopped answer and a failed one', async () => {
    const slow = fakeApi([{ type: 'delta', text: 'Par' }, { type: 'delta', text: 'tial' }, done()])
    const chat = useChat(() => 'en', slow.api)
    const pending = chat.ask('Q')
    chat.stop()
    await pending
    expect(chat.messages.value[1]!.status).toBe('stopped')

    const failing = fakeApi([], new ApiError(503, 'chat_unavailable', 'Off'))
    const other = useChat(() => 'en', failing.api)
    await other.ask('Q')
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

    expect(wrapper.find('[role="log"] img').exists()).toBe(false)
    expect(wrapper.get('[role="log"]').text()).toContain('<img src=x onerror=alert(1)>')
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

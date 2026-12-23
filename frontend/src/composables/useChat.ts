import { computed, getCurrentScope, onScopeDispose, ref } from 'vue'

import { ApiError, chatApi } from '@/api'
import {
  type ChatApi,
  MAX_HISTORY_TURN_LENGTH,
  MAX_HISTORY_TURNS,
  MAX_QUESTION_LENGTH,
} from '@/api/chat'
import type { ChatMode, ChatSource, ChatTurn, Locale } from '@/api/types'

export type MessageStatus = 'streaming' | 'answered' | 'declined' | 'truncated' | 'stopped' | 'error'

export interface ChatMessage {
  id: number
  role: 'user' | 'assistant'
  text: string
  status: MessageStatus
  sources: ChatSource[]
  /** The persona that answered (assistant messages). */
  mode: ChatMode
  error?: ApiError
}

export interface AskOptions {
  locale: Locale
  mode: ChatMode
  api?: ChatApi
}

/** One conversation with the assistant. Only answered exchanges are sent back as history. */
export function useChat(defaultApi: ChatApi = chatApi) {
  const messages = ref<ChatMessage[]>([])
  const busy = computed(() => messages.value.some((m) => m.status === 'streaming'))
  let controller: AbortController | undefined
  let nextId = 0

  function history(): ChatTurn[] {
    const turns: ChatTurn[] = []
    const all = messages.value
    for (let i = 0; i + 1 < all.length; i += 1) {
      const [question, answer] = [all[i], all[i + 1]]
      if (question?.role !== 'user' || answer?.role !== 'assistant') continue
      if (answer.status !== 'answered' && answer.status !== 'truncated') continue
      turns.push({ role: 'user', content: question.text })
      turns.push({ role: 'assistant', content: answer.text.slice(0, MAX_HISTORY_TURN_LENGTH) })
    }
    return turns.slice(-MAX_HISTORY_TURNS)
  }

  function add(
    role: ChatMessage['role'],
    text: string,
    status: MessageStatus,
    mode: ChatMode,
  ): ChatMessage {
    messages.value.push({ id: (nextId += 1), role, text, status, sources: [], mode })
    return messages.value[messages.value.length - 1] as ChatMessage
  }

  async function ask(rawQuestion: string, { locale, mode, api = defaultApi }: AskOptions): Promise<void> {
    const question = rawQuestion.trim()
    if (!question || question.length > MAX_QUESTION_LENGTH || busy.value) return
    const turns = history()
    add('user', question, 'answered', mode)
    const answer = add('assistant', '', 'streaming', mode)
    controller = new AbortController()
    try {
      const request = { question, history: turns, mode }
      for await (const event of api.ask(request, locale, controller.signal)) {
        if (event.type === 'delta') {
          answer.text += event.text
        } else {
          answer.status = event.finish
          answer.sources = event.sources
        }
      }
      if (answer.status === 'streaming') answer.status = 'answered'
    } catch (error) {
      if (error instanceof DOMException && error.name === 'AbortError') {
        answer.status = 'stopped'
      } else {
        answer.status = 'error'
        answer.error = error instanceof ApiError ? error : undefined
      }
    } finally {
      controller = undefined
    }
  }

  function stop(): void {
    controller?.abort()
  }

  function clear(): void {
    stop()
    messages.value = []
  }

  if (getCurrentScope()) onScopeDispose(stop)

  return { messages, busy, ask, stop, clear }
}

import { computed, getCurrentScope, onScopeDispose, ref } from 'vue'

import { ApiError, chatApi } from '@/api'
import {
  type ChatApi,
  MAX_HISTORY_TURN_LENGTH,
  MAX_HISTORY_TURNS,
  MAX_QUESTION_LENGTH,
} from '@/api/chat'
import type { ChatDone, ChatMode, ChatRating, ChatSource, ChatTurn, Locale } from '@/api/types'
import { prefersMotion, Typewriter, type TypewriterOptions } from '@/chat/typewriter'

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
  /** Set once the answer is complete; lets the visitor rate it. */
  feedbackToken?: string
  rating?: ChatRating | null
}

export interface AskOptions {
  locale: Locale
  mode: ChatMode
  api?: ChatApi
}

/**
 * One conversation with the assistant. Only answered exchanges are sent back as history.
 * Answers are typed out as they stream, unless the visitor prefers reduced motion.
 */
export function useChat(
  defaultApi: ChatApi = chatApi,
  typing: () => TypewriterOptions = () => ({ instant: !prefersMotion() }),
) {
  const messages = ref<ChatMessage[]>([])
  const busy = computed(() => messages.value.some((m) => m.status === 'streaming'))
  let controller: AbortController | undefined
  let typewriter: Typewriter | undefined
  let stopped = false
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
    typewriter = new Typewriter((text) => {
      answer.text += text
    }, typing())
    stopped = false
    let finished: ChatDone | undefined
    try {
      const request = { question, history: turns, mode }
      for await (const event of api.ask(request, locale, controller.signal)) {
        if (event.type === 'delta') typewriter.push(event.text)
        else finished = event
      }
      await typewriter.drain()
      if (stopped) {
        answer.status = 'stopped'
      } else {
        answer.status = finished?.finish ?? 'answered'
        answer.sources = finished?.sources ?? []
        answer.feedbackToken = finished?.feedback_token ?? undefined
      }
    } catch (error) {
      if (error instanceof DOMException && error.name === 'AbortError') {
        answer.status = 'stopped'
      } else {
        typewriter.flush()
        answer.status = 'error'
        answer.error = error instanceof ApiError ? error : undefined
      }
    } finally {
      controller = undefined
      typewriter = undefined
    }
  }

  /**
   * Rates an answer; picking the same rating again takes it back. Shown at once, undone if the
   * server refuses it.
   */
  async function rate(message: ChatMessage, rating: ChatRating, api: ChatApi = defaultApi): Promise<void> {
    const token = message.feedbackToken
    if (!token) return
    const previous = message.rating ?? null
    const next = previous === rating ? null : rating
    message.rating = next
    try {
      await api.rate(token, next)
    } catch {
      if (message.rating === next) message.rating = previous
    }
  }

  function stop(): void {
    stopped = true
    typewriter?.cancel()
    controller?.abort()
  }

  function clear(): void {
    stop()
    messages.value = []
  }

  if (getCurrentScope()) onScopeDispose(stop)

  return { messages, busy, ask, rate, stop, clear }
}

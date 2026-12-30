import { ApiError } from './errors'
import type { HttpClient } from './http'
import { readSse } from './sse'
import type { ChatDone, ChatRating, ChatRequest, ChatStreamEvent, Locale } from './types'

export const MAX_QUESTION_LENGTH = 500
export const MAX_HISTORY_TURNS = 4
export const MAX_HISTORY_TURN_LENGTH = 1000

export interface ChatApi {
  /** Streams the answer; an error sent mid-stream is thrown as an ApiError. */
  ask(request: ChatRequest, lang: Locale, signal?: AbortSignal): AsyncGenerator<ChatStreamEvent>
  /** `null` takes the rating back. */
  rate(feedbackToken: string, rating: ChatRating | null): Promise<void>
}

interface StreamError {
  code: string
  message: string
  details?: Record<string, unknown>
}

export const createChatApi = (http: HttpClient): ChatApi => ({
  async *ask(request, lang, signal) {
    const stream = await http.stream('/chat', { query: { lang }, body: request, signal })
    for await (const message of readSse(stream)) {
      const payload: unknown = JSON.parse(message.data)
      if (message.event === 'delta') {
        yield { type: 'delta', text: (payload as { text: string }).text }
      } else if (message.event === 'done') {
        yield { type: 'done', ...(payload as ChatDone) }
      } else if (message.event === 'error') {
        const { code, message: text, details } = payload as StreamError
        throw new ApiError(200, code, text, details ?? {})
      }
    }
  },
  async rate(feedbackToken, rating) {
    await http.request<void>('POST', '/chat/feedback', { body: { feedback_token: feedbackToken, rating } })
  },
})

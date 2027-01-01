import type { HttpClient } from './http'
import type { ChatMode, ChatRating, QuestionOutcome, QuestionPage } from './types'

export interface QuestionQuery {
  outcome?: QuestionOutcome
  mode?: ChatMode
  rating?: ChatRating
  flagged?: boolean
  limit?: number
  offset?: number
}

export interface ChatQuestionsApi {
  list(query: QuestionQuery): Promise<QuestionPage>
}

export function createChatQuestionsApi(http: HttpClient): ChatQuestionsApi {
  return {
    list: ({ flagged, ...query }) =>
      http.request('GET', '/admin/chat-questions', {
        query: { ...query, flagged: flagged === undefined ? undefined : String(flagged) },
      }),
  }
}

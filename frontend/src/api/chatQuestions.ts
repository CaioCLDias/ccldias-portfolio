import type { HttpClient } from './http'
import type { ChatMode, QuestionOutcome, QuestionPage } from './types'

export interface QuestionQuery {
  outcome?: QuestionOutcome
  mode?: ChatMode
  limit?: number
  offset?: number
}

export interface ChatQuestionsApi {
  list(query: QuestionQuery): Promise<QuestionPage>
}

export function createChatQuestionsApi(http: HttpClient): ChatQuestionsApi {
  return {
    list: (query) => http.request('GET', '/admin/chat-questions', { query: { ...query } }),
  }
}

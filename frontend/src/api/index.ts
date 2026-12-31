import { createAdminApi } from './admin'
import { createChatApi } from './chat'
import { createChatQuestionsApi } from './chatQuestions'
import { createHttpClient } from './http'
import { createKnowledgeApi } from './knowledge'
import { createMediaApi } from './media'
import { createPublicApi } from './public'

const http = createHttpClient()

export const publicApi = createPublicApi(http)
export const adminApi = createAdminApi(http)
export const chatApi = createChatApi(http)
export const mediaApi = createMediaApi(http)
export const chatQuestionsApi = createChatQuestionsApi(http)
export const knowledgeApi = createKnowledgeApi(http)
export { ApiError } from './errors'
export type * from './types'

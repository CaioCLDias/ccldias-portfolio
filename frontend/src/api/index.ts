import { createAdminApi } from './admin'
import { createChatApi } from './chat'
import { createHttpClient } from './http'
import { createPublicApi } from './public'

const http = createHttpClient()

export const publicApi = createPublicApi(http)
export const adminApi = createAdminApi(http)
export const chatApi = createChatApi(http)
export { ApiError } from './errors'
export type * from './types'

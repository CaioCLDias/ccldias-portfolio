import { createAdminApi } from './admin'
import { createHttpClient } from './http'
import { createPublicApi } from './public'

const http = createHttpClient()

export const publicApi = createPublicApi(http)
export const adminApi = createAdminApi(http)
export { ApiError } from './errors'
export type * from './types'

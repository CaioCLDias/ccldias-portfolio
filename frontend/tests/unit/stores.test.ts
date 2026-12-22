import { createPinia, setActivePinia } from 'pinia'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import { ApiError } from '@/api'
import { useAuthStore } from '@/stores/auth'
import { usePortfolioStore } from '@/stores/portfolio'

import { resume } from './helpers'

const api = vi.hoisted(() => ({
  publicApi: { resume: vi.fn() },
  adminApi: { me: vi.fn(), login: vi.fn(), logout: vi.fn() },
}))
vi.mock('@/api', async (original) => ({ ...(await original<object>()), ...api }))

beforeEach(() => {
  setActivePinia(createPinia())
  vi.clearAllMocks()
})

describe('portfolio store', () => {
  it('loads each language once, even with concurrent callers', async () => {
    api.publicApi.resume.mockResolvedValue(resume())
    const store = usePortfolioStore()

    await Promise.all([store.load('en'), store.load('en')])
    await store.load('en')

    expect(api.publicApi.resume).toHaveBeenCalledTimes(1)
    expect(store.resumes.en?.profile.full_name).toBe('Caio Dias')
  })

  it('keeps the error per language and clears it on a successful reload', async () => {
    api.publicApi.resume.mockRejectedValueOnce(new ApiError(0, 'network_error', 'down'))
    const store = usePortfolioStore()

    await store.load('pt')
    expect(store.errors.pt?.code).toBe('network_error')

    api.publicApi.resume.mockResolvedValueOnce(resume({ locale: 'pt' }))
    await store.load('pt', true)
    expect(store.errors.pt).toBeUndefined()
    expect(store.resumes.pt).toBeDefined()
  })
})

describe('auth store', () => {
  it('checks the session once and treats 401 as signed out', async () => {
    api.adminApi.me.mockRejectedValue(new ApiError(401, 'not_authenticated', 'no'))
    const auth = useAuthStore()

    expect(await auth.ensureSession()).toBe(false)
    expect(await auth.ensureSession()).toBe(false)
    expect(api.adminApi.me).toHaveBeenCalledTimes(1)
  })

  it('rethrows unexpected failures', async () => {
    api.adminApi.me.mockRejectedValue(new ApiError(0, 'network_error', 'down'))

    await expect(useAuthStore().ensureSession()).rejects.toMatchObject({ code: 'network_error' })
  })

  it('logs in, loads the admin and clears it on logout', async () => {
    api.adminApi.me.mockResolvedValue({ email: 'a@b.co' })
    const auth = useAuthStore()

    await auth.login({ email: 'a@b.co', password: 'x', totp_code: '123456' })
    expect(auth.admin).toEqual({ email: 'a@b.co' })

    await auth.logout()
    expect(auth.admin).toBeNull()
  })
})

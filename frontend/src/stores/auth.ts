import { defineStore } from 'pinia'
import { ref } from 'vue'

import { adminApi, ApiError } from '@/api'
import type { AdminMe, LoginRequest } from '@/api/types'

export const useAuthStore = defineStore('auth', () => {
  const admin = ref<AdminMe | null>(null)
  const checked = ref(false)

  /** Asks the backend once whether the session cookie is valid. */
  async function ensureSession(): Promise<boolean> {
    if (checked.value) return admin.value !== null
    try {
      admin.value = await adminApi.me()
    } catch (error) {
      if (!(error instanceof ApiError && error.isUnauthenticated)) throw error
      admin.value = null
    } finally {
      checked.value = true
    }
    return admin.value !== null
  }

  async function login(credentials: LoginRequest): Promise<void> {
    await adminApi.login(credentials)
    admin.value = await adminApi.me()
    checked.value = true
  }

  async function logout(): Promise<void> {
    try {
      await adminApi.logout()
    } finally {
      admin.value = null
    }
  }

  function sessionEnded(): void {
    admin.value = null
  }

  return { admin, checked, ensureSession, login, logout, sessionEnded }
})

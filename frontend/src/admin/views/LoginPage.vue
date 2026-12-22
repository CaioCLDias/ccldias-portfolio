<script setup lang="ts">
import { reactive, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { useRoute, useRouter } from 'vue-router'

import { useDocumentMeta } from '@/composables/useDocumentMeta'
import { useErrorMessage } from '@/composables/useErrorMessage'
import { useAuthStore } from '@/stores/auth'

const { t } = useI18n()
const auth = useAuthStore()
const route = useRoute()
const router = useRouter()
const errorMessage = useErrorMessage()

const form = reactive({ email: '', password: '', totp_code: '' })
const submitting = ref(false)
const error = ref('')

function safeRedirect(target: unknown): string {
  return typeof target === 'string' && target.startsWith('/admin') ? target : '/admin'
}

async function submit(): Promise<void> {
  submitting.value = true
  error.value = ''
  try {
    await auth.login({ ...form, email: form.email.trim() })
    await router.replace(safeRedirect(route.query.redirect))
  } catch (cause) {
    error.value = errorMessage(cause)
    form.totp_code = ''
  } finally {
    submitting.value = false
  }
}

useDocumentMeta(() => ({ title: t('admin.login.title') }))
</script>

<template>
  <main class="flex min-h-screen items-center justify-center bg-gray-950 p-4">
    <form
      class="w-full max-w-sm space-y-4 rounded-lg bg-gray-900 p-6 shadow-lg"
      novalidate
      @submit.prevent="submit"
    >
      <h1 class="text-2xl font-bold">
        {{ t('admin.login.title') }}
      </h1>
      <div>
        <label
          for="login-email"
          class="admin-label"
        >{{ t('admin.login.email') }}</label>
        <input
          id="login-email"
          v-model="form.email"
          type="email"
          autocomplete="username"
          required
          class="admin-input"
        >
      </div>
      <div>
        <label
          for="login-password"
          class="admin-label"
        >{{ t('admin.login.password') }}</label>
        <input
          id="login-password"
          v-model="form.password"
          type="password"
          autocomplete="current-password"
          required
          class="admin-input"
        >
      </div>
      <div>
        <label
          for="login-totp"
          class="admin-label"
        >{{ t('admin.login.totp') }}</label>
        <input
          id="login-totp"
          v-model="form.totp_code"
          inputmode="numeric"
          autocomplete="one-time-code"
          pattern="\d{6}"
          maxlength="6"
          required
          class="admin-input tracking-widest"
          aria-describedby="login-totp-hint"
        >
        <p
          id="login-totp-hint"
          class="mt-1 text-xs text-gray-400"
        >
          {{ t('admin.login.totpHint') }}
        </p>
      </div>
      <p
        v-if="error"
        role="alert"
        class="rounded bg-red-950 p-2 text-sm text-red-200"
      >
        {{ error }}
      </p>
      <button
        type="submit"
        class="btn-primary w-full"
        :disabled="submitting"
      >
        {{ submitting ? t('admin.login.submitting') : t('admin.login.submit') }}
      </button>
    </form>
  </main>
</template>

<script setup lang="ts">
import { useI18n } from 'vue-i18n'
import { useRouter } from 'vue-router'

import LanguageSwitcher from '@/components/LanguageSwitcher.vue'
import { useAuthStore } from '@/stores/auth'

import { RESOURCES } from './resources'

const { t } = useI18n()
const auth = useAuthStore()
const router = useRouter()

async function logout(): Promise<void> {
  await auth.logout().catch(() => undefined)
  await router.push({ name: 'admin-login' })
}
</script>

<template>
  <div class="min-h-screen bg-gray-950 text-gray-100">
    <header class="border-b border-gray-800 bg-gray-900">
      <div class="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-3 p-3">
        <RouterLink
          to="/admin"
          class="text-lg font-bold"
        >{{ t('admin.title') }} · ccldias.com</RouterLink>
        <div class="flex items-center gap-3 text-sm">
          <span
            v-if="auth.admin"
            class="text-gray-300"
          >{{ t('admin.signedInAs', { email: auth.admin.email }) }}</span>
          <LanguageSwitcher />
          <button
            type="button"
            class="btn-secondary py-1"
            @click="logout"
          >
            {{ t('admin.logout') }}
          </button>
        </div>
      </div>
    </header>
    <div class="mx-auto flex max-w-6xl flex-col gap-6 p-4 md:flex-row">
      <nav
        :aria-label="t('admin.title')"
        class="md:w-48"
      >
        <ul class="flex flex-wrap gap-1 md:flex-col">
          <li
            v-for="resource in RESOURCES"
            :key="resource.path"
          >
            <RouterLink
              :to="{ name: 'admin-list', params: { resource: resource.path } }"
              class="block rounded px-3 py-2 hover:bg-white/10"
              active-class="bg-blue-600 hover:bg-blue-600"
            >
              {{ t(`admin.resources.${resource.path}`) }}
            </RouterLink>
          </li>
          <li class="md:mt-3 md:border-t md:border-gray-800 md:pt-3">
            <RouterLink
              :to="{ name: 'admin-questions' }"
              class="block rounded px-3 py-2 hover:bg-white/10"
              active-class="bg-blue-600 hover:bg-blue-600"
            >
              {{ t('admin.questions.title') }}
            </RouterLink>
          </li>
          <li>
            <RouterLink
              :to="{ name: 'admin-deny-terms' }"
              class="block rounded px-3 py-2 hover:bg-white/10"
              active-class="bg-blue-600 hover:bg-blue-600"
            >
              {{ t('admin.denyTerms.title') }}
            </RouterLink>
          </li>
        </ul>
      </nav>
      <main class="min-w-0 flex-1">
        <RouterView :key="$route.fullPath" />
      </main>
    </div>
  </div>
</template>

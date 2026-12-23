<script setup lang="ts">
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'
import { useRoute } from 'vue-router'

import AppFooter from '@/components/AppFooter.vue'
import AppHeader from '@/components/AppHeader.vue'
import ChatLauncher from '@/components/chat/ChatLauncher.vue'
import { useLocale } from '@/composables/useLocale'
import { usePortfolioStore } from '@/stores/portfolio'

const { t } = useI18n()
const route = useRoute()
const store = usePortfolioStore()
const { locale } = useLocale()
const profile = computed(() => store.resumes[locale.value]?.profile)
</script>

<template>
  <RouterView v-if="route.meta.admin" />
  <div
    v-else
    class="starfield flex min-h-screen flex-col pb-20 print:bg-none print:pb-0"
  >
    <a
      href="#main"
      class="sr-only focus:not-sr-only focus:absolute focus:left-2 focus:top-2 focus:z-50 focus:rounded focus:bg-white focus:p-2 focus:text-black"
    >
      {{ t('nav.skip') }}
    </a>
    <AppHeader :profile="profile" />
    <main
      id="main"
      class="mx-auto mt-28 w-full max-w-5xl sm:mt-20 flex-grow p-4 print:mt-0 print:max-w-none print:p-0"
    >
      <RouterView />
    </main>
    <AppFooter />
    <ChatLauncher />
  </div>
</template>

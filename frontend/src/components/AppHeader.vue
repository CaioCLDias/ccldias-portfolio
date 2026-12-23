<script setup lang="ts">
import { useI18n } from 'vue-i18n'

import type { Profile } from '@/api/types'

import LanguageSwitcher from './LanguageSwitcher.vue'
import SocialLinks from './SocialLinks.vue'

defineProps<{ profile?: Profile }>()
const { t } = useI18n()

const links = [
  { to: '/', label: 'nav.home', exact: true },
  { to: '/about', label: 'nav.about', exact: false },
  { to: '/projects', label: 'nav.projects', exact: false },
  { to: '/resume', label: 'nav.resume', exact: false },
] as const
</script>

<template>
  <header class="print:hidden fixed inset-x-0 top-0 z-40 border-b border-surface-line bg-surface/90 backdrop-blur">
    <div class="mx-auto flex max-w-5xl items-center justify-between gap-4 p-3">
      <nav
        :aria-label="t('nav.main')"
        class="flex flex-wrap gap-1 sm:gap-2"
      >
        <RouterLink
          v-for="link in links"
          :key="link.to"
          :to="link.to"
          class="nav-link"
          :exact-active-class="link.exact ? 'nav-link--active' : ''"
          :active-class="link.exact ? '' : 'nav-link--active'"
        >
          {{ t(link.label) }}
        </RouterLink>
      </nav>
      <div class="flex shrink-0 items-center gap-2 sm:gap-3">
        <SocialLinks
          :profile="profile"
          :size="20"
          class="gap-1"
        />
        <LanguageSwitcher />
      </div>
    </div>
  </header>
</template>

<style scoped>
.nav-link {
  @apply rounded px-3 py-2 text-gray-400 transition-colors hover:text-gray-50 focus-visible:outline focus-visible:outline-2 focus-visible:outline-accent;
}
.nav-link--active {
  @apply text-accent underline decoration-2 underline-offset-8 hover:text-accent;
}
</style>

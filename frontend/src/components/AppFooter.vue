<script setup lang="ts">
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'

import githubIcon from '@/assets/icons/github.svg'
import linkedinIcon from '@/assets/icons/linkedin.svg'
import type { Profile } from '@/api/types'

const props = defineProps<{ profile?: Profile }>()
const { t } = useI18n()

const links = computed(() =>
  [
    { href: props.profile?.linkedin_url, icon: linkedinIcon, label: 'LinkedIn' },
    { href: props.profile?.github_url, icon: githubIcon, label: 'GitHub' },
  ].filter((link): link is { href: string; icon: string; label: string } => Boolean(link.href)),
)
const year = new Date().getFullYear()
</script>

<template>
  <footer class="print:hidden mt-8 p-4 text-center text-sm text-gray-300">
    <ul
      v-if="links.length"
      class="mb-4 flex justify-center gap-4"
    >
      <li
        v-for="link in links"
        :key="link.label"
      >
        <a
          :href="link.href"
          target="_blank"
          rel="noopener noreferrer"
          class="inline-block rounded p-1 focus-visible:outline focus-visible:outline-2 focus-visible:outline-accent"
        >
          <img
            :src="link.icon"
            :alt="link.label"
            width="24"
            height="24"
            class="h-6 w-6"
          >
        </a>
      </li>
    </ul>
    <p>&copy; {{ year }} CCLDIAS. {{ t('footer.rights') }}</p>
  </footer>
</template>

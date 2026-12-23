<script setup lang="ts">
import { computed } from 'vue'

import githubIcon from '@/assets/icons/github.svg'
import linkedinIcon from '@/assets/icons/linkedin.svg'
import type { Profile } from '@/api/types'

const props = withDefaults(defineProps<{ profile?: Profile; size?: number }>(), { profile: undefined, size: 24 })

const links = computed(() =>
  [
    { href: props.profile?.linkedin_url, icon: linkedinIcon, label: 'LinkedIn' },
    { href: props.profile?.github_url, icon: githubIcon, label: 'GitHub' },
  ].filter((link): link is { href: string; icon: string; label: string } => Boolean(link.href)),
)
</script>

<template>
  <ul
    v-if="links.length"
    class="flex shrink-0 items-center gap-2"
  >
    <li
      v-for="link in links"
      :key="link.label"
    >
      <a
        :href="link.href"
        target="_blank"
        rel="noopener noreferrer"
        class="inline-block rounded p-1 opacity-80 transition-opacity hover:opacity-100 focus-visible:outline focus-visible:outline-2 focus-visible:outline-accent"
      >
        <img
          :src="link.icon"
          :alt="link.label"
          :width="size"
          :height="size"
          class="max-w-none"
          :style="{ width: `${size}px`, height: `${size}px` }"
        >
      </a>
    </li>
  </ul>
</template>

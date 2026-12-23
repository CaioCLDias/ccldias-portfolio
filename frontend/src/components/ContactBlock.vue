<script setup lang="ts">
import { computed, defineAsyncComponent, useId } from 'vue'
import { useI18n } from 'vue-i18n'

import type { Profile } from '@/api/types'

const BlackHole = defineAsyncComponent(() => import('@/components/BlackHole.vue'))

const props = defineProps<{ profile: Profile }>()
const { t } = useI18n()
const id = useId()

const links = computed(() =>
  [
    { href: `mailto:${props.profile.email}`, label: t('contact.email') },
    { href: props.profile.linkedin_url, label: 'LinkedIn' },
    { href: props.profile.github_url, label: 'GitHub' },
  ].filter((link): link is { href: string; label: string } => Boolean(link.href)),
)
</script>

<template>
  <section
    class="flex flex-col items-center gap-6 rounded-lg border border-surface-line bg-surface-raised p-6 md:flex-row md:justify-between"
    :aria-labelledby="`${id}-title`"
  >
    <div class="self-start md:self-center">
      <p
        aria-hidden="true"
        class="font-mono text-sm text-gray-500"
      >
        return contact
      </p>
      <h2
        :id="`${id}-title`"
        class="mb-4 text-3xl font-bold text-gray-50"
      >
        {{ t('contact.title') }}
      </h2>
      <ul class="flex flex-wrap gap-2">
        <li
          v-for="link in links"
          :key="link.label"
        >
          <a
            :href="link.href"
            :target="link.href.startsWith('mailto:') ? undefined : '_blank'"
            rel="noopener noreferrer"
            class="inline-block rounded-full border border-gray-600 px-3 py-1 font-mono text-sm text-gray-200 hover:border-accent hover:text-white"
          >{{ link.label }}</a>
        </li>
        <li>
          <RouterLink
            to="/resume"
            class="inline-block rounded-full border border-gray-600 px-3 py-1 font-mono text-sm text-gray-200 hover:border-accent hover:text-white"
          >
            {{ t('contact.resume') }}
          </RouterLink>
        </li>
      </ul>
    </div>
    <BlackHole class="h-40 w-60 shrink-0 md:h-48 md:w-72" />
  </section>
</template>

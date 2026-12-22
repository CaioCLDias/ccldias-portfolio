<script setup lang="ts">
import { useI18n } from 'vue-i18n'

import type { Project } from '@/api/types'

const props = defineProps<{ project: Project }>()
const { t } = useI18n()

/** Visible text stays short; screen readers hear which project the link belongs to. */
const label = (key: string) => `${t(key)}: ${props.project.name}`
</script>

<template>
  <article class="flex h-full flex-col justify-between rounded-lg border border-surface-line bg-surface-raised p-4 transition-colors hover:border-accent/50">
    <div>
      <img
        v-if="project.image_url"
        :src="project.image_url"
        alt=""
        loading="lazy"
        decoding="async"
        class="mb-4 aspect-video w-full rounded border border-surface-line object-cover"
      >
      <h3 class="mb-2 text-xl font-bold text-white">
        {{ project.name }}
      </h3>
      <p class="mb-4 text-sm text-gray-300">
        {{ project.description }}
      </p>
    </div>
    <div class="mt-2 flex flex-wrap items-center gap-4">
      <a
        v-if="project.url"
        :href="project.url"
        target="_blank"
        rel="noopener noreferrer"
        class="link"
        :aria-label="label('projects.site')"
      >
        {{ t('projects.site') }}
      </a>
      <a
        v-if="project.repository_url"
        :href="project.repository_url"
        target="_blank"
        rel="noopener noreferrer"
        class="link"
        :aria-label="label('projects.repository')"
      >
        {{ t('projects.repository') }}
      </a>
      <RouterLink
        :to="{ name: 'project', params: { slug: project.slug } }"
        class="link"
        :aria-label="label('projects.details')"
      >
        {{ t('projects.details') }}
      </RouterLink>
    </div>
  </article>
</template>

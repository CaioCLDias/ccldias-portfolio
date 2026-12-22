<script setup lang="ts">
import { useI18n } from 'vue-i18n'

import type { Project } from '@/api/types'

const props = defineProps<{ project: Project }>()
const { t } = useI18n()

/** Visible text stays short; screen readers hear which project the link belongs to. */
const label = (key: string) => `${t(key)}: ${props.project.name}`
</script>

<template>
  <article class="flex h-full flex-col justify-between rounded-lg bg-gray-800 p-4">
    <div>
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
        class="link text-blue-300"
        :aria-label="label('projects.site')"
      >
        {{ t('projects.site') }}
      </a>
      <a
        v-if="project.repository_url"
        :href="project.repository_url"
        target="_blank"
        rel="noopener noreferrer"
        class="link text-green-300"
        :aria-label="label('projects.repository')"
      >
        {{ t('projects.repository') }}
      </a>
      <RouterLink
        :to="{ name: 'project', params: { slug: project.slug } }"
        class="link text-yellow-300"
        :aria-label="label('projects.details')"
      >
        {{ t('projects.details') }}
      </RouterLink>
    </div>
  </article>
</template>

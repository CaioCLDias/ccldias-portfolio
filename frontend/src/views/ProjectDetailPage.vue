<script setup lang="ts">
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'

import AsyncContent from '@/components/AsyncContent.vue'
import ProseText from '@/components/ProseText.vue'
import { useDocumentMeta } from '@/composables/useDocumentMeta'
import { useResume } from '@/composables/useResume'

import NotFoundPage from './NotFoundPage.vue'

const props = defineProps<{ slug: string }>()
const { t } = useI18n()
const { resume, error, loading, reload } = useResume()
const project = computed(() => resume.value?.projects.find((item) => item.slug === props.slug))

useDocumentMeta(() => ({ title: project.value?.name, description: project.value?.description }))
</script>

<template>
  <AsyncContent
    :ready="!!resume"
    :loading="loading"
    :error="error"
    @retry="reload"
  >
    <article
      v-if="project"
      class="mx-auto max-w-3xl"
    >
      <RouterLink
        to="/projects"
        class="link"
      >← {{ t('projects.back') }}</RouterLink>
      <h1 class="mb-2 mt-6 text-4xl font-bold">
        {{ project.name }}
      </h1>
      <p class="mb-6 text-sm uppercase tracking-wide text-gray-400">
        {{ t(`projects.kind.${project.kind}`) }}
      </p>
      <p class="mb-6 text-xl">
        {{ project.description }}
      </p>
      <img
        v-if="project.image_url"
        :src="project.image_url"
        :alt="t('projects.imageAlt', { name: project.name })"
        class="mb-8 max-h-[32rem] w-full rounded-lg border border-surface-line bg-surface-raised object-contain"
      >
      <ProseText
        v-if="project.details"
        :text="project.details"
        class="text-lg text-gray-100"
      />

      <template v-if="project.technologies.length">
        <h2 class="mb-2 mt-8 text-2xl font-bold text-accent">
          {{ t('projects.technologies') }}
        </h2>
        <ul class="flex flex-wrap gap-2">
          <li
            v-for="tech in project.technologies"
            :key="tech"
            class="code-tag"
          >
            {{ tech }}
          </li>
        </ul>
      </template>

      <div class="mt-8 flex flex-wrap gap-4">
        <a
          v-if="project.url"
          :href="project.url"
          target="_blank"
          rel="noopener noreferrer"
          class="btn-primary"
        >{{ t('projects.site') }}</a>
        <a
          v-if="project.repository_url"
          :href="project.repository_url"
          target="_blank"
          rel="noopener noreferrer"
          class="btn-secondary"
        >{{ t('projects.repository') }}</a>
      </div>
    </article>
    <NotFoundPage v-else />
  </AsyncContent>
</template>

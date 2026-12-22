<script setup lang="ts">
import { useI18n } from 'vue-i18n'

import AsyncContent from '@/components/AsyncContent.vue'
import ProjectCard from '@/components/ProjectCard.vue'
import { useDocumentMeta } from '@/composables/useDocumentMeta'
import { useResume } from '@/composables/useResume'

const { t } = useI18n()
const { resume, error, loading, reload } = useResume()

useDocumentMeta(() => ({ title: t('projects.title') }))
</script>

<template>
  <AsyncContent
    :ready="!!resume"
    :loading="loading"
    :error="error"
    @retry="reload"
  >
    <section v-if="resume">
      <h1 class="mb-8 text-5xl font-bold">
        {{ t('projects.title') }}
      </h1>
      <ul class="grid grid-cols-1 gap-4 md:grid-cols-2 lg:grid-cols-3">
        <li
          v-for="project in resume.projects"
          :key="project.slug"
        >
          <ProjectCard :project="project" />
        </li>
      </ul>
    </section>
  </AsyncContent>
</template>

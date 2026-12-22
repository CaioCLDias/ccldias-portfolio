<script setup lang="ts">
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'

import AsyncContent from '@/components/AsyncContent.vue'
import { useDocumentMeta } from '@/composables/useDocumentMeta'
import { useLocale } from '@/composables/useLocale'
import { useResume } from '@/composables/useResume'
import { formatMonthYear, formatPeriod } from '@/utils/dates'

const { t } = useI18n()
const { locale } = useLocale()
const { resume, error, loading, reload } = useResume()

const period = (start: string, end: string | null) =>
  formatPeriod(start, end, locale.value, t('date.present'))
const skillGroups = computed(() => {
  const groups = new Map<string, string[]>()
  for (const skill of resume.value?.skills ?? []) {
    groups.set(skill.category, [...(groups.get(skill.category) ?? []), skill.name])
  }
  return [...groups.entries()]
})
const projects = computed(() => resume.value?.projects.filter((p) => p.featured) ?? [])

const print = () => window.print()

useDocumentMeta(() => ({ title: t('resume.title'), description: resume.value?.profile.summary }))
</script>

<template>
  <AsyncContent
    :ready="!!resume"
    :loading="loading"
    :error="error"
    @retry="reload"
  >
    <article
      v-if="resume"
      class="resume mx-auto max-w-3xl rounded-lg bg-white p-8 text-gray-900 shadow-lg"
    >
      <div class="mb-6 flex justify-end print:hidden">
        <button
          type="button"
          class="btn-primary"
          @click="print"
        >
          {{ t('resume.print') }}
        </button>
      </div>

      <header class="border-b border-gray-300 pb-4">
        <h1 class="text-3xl font-bold">
          {{ resume.profile.full_name }}
        </h1>
        <p class="text-lg text-blue-800">
          {{ resume.profile.headline }}
        </p>
        <p class="mt-2 text-sm">
          <span class="sr-only">{{ t('resume.contact') }}: </span>
          <a
            :href="`mailto:${resume.profile.email}`"
            class="underline"
          >{{ resume.profile.email }}</a>
          <template v-if="resume.profile.linkedin_url">
            · <a
              :href="resume.profile.linkedin_url"
              class="underline"
            >{{ resume.profile.linkedin_url.replace(/^https?:\/\/(www\.)?/, '') }}</a>
          </template>
          <template v-if="resume.profile.github_url">
            · <a
              :href="resume.profile.github_url"
              class="underline"
            >{{ resume.profile.github_url.replace(/^https?:\/\/(www\.)?/, '') }}</a>
          </template>
        </p>
      </header>

      <section class="resume-section">
        <h2>{{ t('resume.summary') }}</h2>
        <p>{{ resume.profile.summary }}</p>
      </section>

      <section
        v-if="resume.experiences.length"
        class="resume-section"
      >
        <h2>{{ t('resume.experience') }}</h2>
        <div
          v-for="(item, index) in resume.experiences"
          :key="index"
          class="resume-entry"
        >
          <div class="flex flex-wrap justify-between gap-x-4">
            <h3>{{ item.title }} — {{ item.company }}</h3>
            <span class="text-sm text-gray-600">{{ period(item.start_date, item.end_date) }}</span>
          </div>
          <p>{{ item.summary || item.description }}</p>
          <p
            v-if="item.technologies.length"
            class="text-sm text-gray-600"
          >
            {{ item.technologies.join(' · ') }}
          </p>
        </div>
      </section>

      <section
        v-if="projects.length"
        class="resume-section"
      >
        <h2>{{ t('resume.projects') }}</h2>
        <div
          v-for="project in projects"
          :key="project.slug"
          class="resume-entry"
        >
          <h3>{{ project.name }}</h3>
          <p>{{ project.description }}</p>
        </div>
      </section>

      <section
        v-if="resume.education.length"
        class="resume-section"
      >
        <h2>{{ t('resume.education') }}</h2>
        <div
          v-for="(item, index) in resume.education"
          :key="index"
          class="resume-entry"
        >
          <div class="flex flex-wrap justify-between gap-x-4">
            <h3>{{ item.title }} — {{ item.institution }}</h3>
            <span class="text-sm text-gray-600">{{ period(item.start_date, item.end_date) }}</span>
          </div>
        </div>
      </section>

      <section
        v-if="resume.certifications.length"
        class="resume-section"
      >
        <h2>{{ t('resume.certifications') }}</h2>
        <div
          v-for="(item, index) in resume.certifications"
          :key="index"
          class="resume-entry"
        >
          <h3>{{ item.name }} — {{ item.issuer }} <span class="text-sm font-normal text-gray-600">({{ formatMonthYear(item.issued_on, locale) }})</span></h3>
        </div>
      </section>

      <section
        v-if="skillGroups.length"
        class="resume-section"
      >
        <h2>{{ t('resume.skills') }}</h2>
        <p
          v-for="[category, names] in skillGroups"
          :key="category"
        >
          <strong>{{ category }}:</strong> {{ names.join(', ') }}
        </p>
      </section>
    </article>
  </AsyncContent>
</template>

<style scoped>
.resume-section {
  @apply mt-6 break-inside-avoid-page;
}
.resume-section h2 {
  @apply mb-2 border-b border-gray-200 pb-1 text-lg font-bold uppercase tracking-wide text-blue-800;
}
.resume-entry {
  @apply mb-3 break-inside-avoid;
}
.resume-entry h3 {
  @apply font-semibold;
}

@media print {
  .resume {
    @apply m-0 max-w-none rounded-none p-0 shadow-none;
  }
}
</style>

<script setup lang="ts">
import { computed, defineAsyncComponent } from 'vue'
import { useI18n } from 'vue-i18n'

import avatar from '@/assets/images/avatar.webp'
import AsyncContent from '@/components/AsyncContent.vue'
import CodeAssignment from '@/components/CodeAssignment.vue'
import ProjectCard from '@/components/ProjectCard.vue'
import ContactBlock from '@/components/ContactBlock.vue'
import SectionTitle from '@/components/SectionTitle.vue'
import TimelineList from '@/components/TimelineList.vue'
import { useDocumentMeta } from '@/composables/useDocumentMeta'
import { useResume } from '@/composables/useResume'
import { useTimelines } from '@/composables/useTimelines'

const ChatWidget = defineAsyncComponent(() => import('@/components/ChatWidget.vue'))

const { t } = useI18n()
const { resume, error, loading, reload } = useResume()
const timelines = useTimelines()

const projects = computed(() => {
  const all = resume.value?.projects ?? []
  const featured = all.filter((project) => project.featured)
  return (featured.length ? featured : all).slice(0, 3)
})
const experience = computed(() =>
  timelines.experiences(resume.value?.experiences.slice(0, 3) ?? [], 'summary'),
)

const firstName = computed(() => resume.value?.profile.full_name.split(' ')[0] ?? '')

// A quiet nod to the trade: the first name, one byte per letter.
const nameInBinary = computed(() =>
  [...firstName.value]
    .map((char) => char.charCodeAt(0).toString(2).padStart(8, '0'))
    .join(' '),
)

// The headline's parts ("Backend | Tech Lead | …") read as a list assigned in code.
const roles = computed(() =>
  (resume.value?.profile.headline ?? '').split('|').map((part) => part.trim()).filter(Boolean),
)

useDocumentMeta(() => ({
  description: resume.value
    ? t('meta.description', { name: resume.value.profile.full_name, headline: resume.value.profile.headline })
    : undefined,
}))
</script>

<template>
  <AsyncContent
    :ready="!!resume"
    :loading="loading"
    :error="error"
    @retry="reload"
  >
    <template v-if="resume">
      <section class="relative flex flex-col-reverse items-center gap-8 py-6 md:flex-row md:justify-between">
        <div
          aria-hidden="true"
          class="grid-backdrop pointer-events-none absolute inset-0 -z-10"
        />
        <div>
          <p
            aria-hidden="true"
            class="mb-3 select-none font-mono text-xs tracking-widest text-gray-700"
          >
            {{ nameInBinary }}
          </p>
          <h1 class="mb-2 text-5xl font-bold text-gray-50">
            {{ resume.profile.full_name }}
          </h1>
          <CodeAssignment
            name="role"
            :value="roles"
            :text="resume.profile.headline"
            class="mb-4 text-sm sm:text-base"
          />
          <p class="max-w-prose text-lg leading-relaxed text-gray-300">
            {{ resume.profile.summary }}
          </p>
        </div>
        <img
          :src="resume.profile.avatar_url ?? avatar"
          :alt="t('home.avatarAlt', { name: resume.profile.full_name })"
          width="240"
          height="240"
          class="h-60 w-60 shrink-0 rounded-full object-cover"
          fetchpriority="high"
        >
      </section>

      <ChatWidget class="mt-12" />

      <section
        class="mt-12"
        aria-labelledby="home-projects"
      >
        <SectionTitle
          id="home-projects"
          code="@featured"
        >
          {{ t('home.projects') }}
        </SectionTitle>
        <ul class="grid grid-cols-1 gap-4 md:grid-cols-2 lg:grid-cols-3">
          <li
            v-for="project in projects"
            :key="project.slug"
          >
            <ProjectCard :project="project" />
          </li>
        </ul>
        <RouterLink
          to="/projects"
          class="link mt-4 inline-block"
        >{{ t('home.seeAllProjects') }}</RouterLink>
      </section>

      <section
        class="mt-16"
        aria-labelledby="home-experience"
      >
        <SectionTitle
          id="home-experience"
          code="def experience():"
        >
          {{ t('home.experience') }}
        </SectionTitle>
        <TimelineList :entries="experience" />
        <RouterLink
          to="/about"
          class="link inline-block"
        >{{ t('home.seeMore') }}</RouterLink>
      </section>

      <ContactBlock
        :profile="resume.profile"
        class="mt-16"
      />
    </template>
  </AsyncContent>
</template>

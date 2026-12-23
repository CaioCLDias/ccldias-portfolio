<script setup lang="ts">
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'

import illustration from '@/assets/images/about.webp'
import AsyncContent from '@/components/AsyncContent.vue'
import ProseText from '@/components/ProseText.vue'
import SectionTitle from '@/components/SectionTitle.vue'
import TimelineList from '@/components/TimelineList.vue'
import { useDocumentMeta } from '@/composables/useDocumentMeta'
import { useResume } from '@/composables/useResume'
import { useTimelines } from '@/composables/useTimelines'

const { t } = useI18n()
const { resume, error, loading, reload } = useResume()
const timelines = useTimelines()

const experience = computed(() =>
  timelines.experiences(resume.value?.experiences ?? [], 'description'),
)
const education = computed(() => timelines.education(resume.value?.education ?? []))

useDocumentMeta(() => ({ title: t('about.title'), description: resume.value?.profile.summary }))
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
      class="mx-auto max-w-3xl"
    >
      <SectionTitle
        level="h1"
        code="class About(Engineer):"
        class="mb-8"
      >
        {{ t('about.title') }}
      </SectionTitle>
      <div class="flow-root">
        <img
          :src="resume.profile.about_image_url ?? illustration"
          :alt="t('about.illustrationAlt', { name: resume.profile.full_name })"
          width="500"
          height="500"
          class="mx-auto mb-6 w-56 md:float-right md:mb-4 md:ml-8 md:w-72"
          loading="lazy"
        >
        <ProseText
          :text="resume.profile.about"
          class="text-lg"
        />
      </div>

      <SectionTitle
        code="def experience(self):"
        class="mt-12"
      >
        {{ t('about.experience') }}
      </SectionTitle>
      <TimelineList :entries="experience" />

      <template v-if="education.length">
        <SectionTitle
          code="def education(self):"
          class="mt-12"
        >
          {{ t('about.education') }}
        </SectionTitle>
        <TimelineList :entries="education" />
      </template>
    </article>
  </AsyncContent>
</template>

<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'

import { ApiError, knowledgeApi } from '@/api'
import type { Finding, PublicationReview } from '@/api/types'
import { useErrorMessage } from '@/composables/useErrorMessage'

/**
 * Status of one knowledge entry and the gate's findings. The server decides: publishing is
 * refused while anything is found, and a published entry with findings stays hidden.
 */
const props = defineProps<{ entryId: number; revision: number }>()
const { t } = useI18n()
const errorMessage = useErrorMessage()

const review = ref<PublicationReview>()
const busy = ref(false)
const error = ref('')

const published = computed(() => review.value?.status === 'published')
const state = computed(() => {
  if (!review.value) return undefined
  if (review.value.visible) return 'visible'
  return published.value ? 'hidden' : 'draft'
})

async function load(): Promise<void> {
  error.value = ''
  try {
    review.value = await knowledgeApi.review(props.entryId)
  } catch (cause) {
    error.value = errorMessage(cause)
  }
}

async function toggle(): Promise<void> {
  busy.value = true
  error.value = ''
  try {
    review.value = published.value
      ? await knowledgeApi.unpublish(props.entryId)
      : await knowledgeApi.publish(props.entryId)
  } catch (cause) {
    error.value = errorMessage(cause)
    const findings = cause instanceof ApiError ? cause.details.findings : undefined
    if (review.value && Array.isArray(findings)) {
      review.value = { ...review.value, findings: findings as Finding[] }
    }
  } finally {
    busy.value = false
  }
}

function describe(finding: Finding): string {
  const field = t(`admin.fields.${finding.field}`)
  const where = finding.locale ? `${field} (${t(`language.${finding.locale}`)})` : field
  const reason = t(`admin.knowledge.reasons.${finding.reason}`)
  return finding.match ? `${where}: ${reason} — ${finding.match}` : `${where}: ${reason}`
}

onMounted(load)
watch(() => props.revision, load)
</script>

<template>
  <section
    class="rounded border border-gray-800 p-4"
    :aria-label="t('admin.knowledge.publication')"
  >
    <div class="flex flex-wrap items-center justify-between gap-3">
      <h2 class="text-lg font-semibold">
        {{ t('admin.knowledge.publication') }}
        <span
          v-if="state"
          data-testid="publication-state"
          class="ml-2 rounded px-2 py-0.5 text-xs font-semibold"
          :class="{
            'bg-green-300 text-black': state === 'visible',
            'bg-red-300 text-black': state === 'hidden',
            'bg-gray-700 text-gray-100': state === 'draft',
          }"
        >{{ t(`admin.knowledge.states.${state}`) }}</span>
      </h2>
      <button
        v-if="review"
        type="button"
        :class="published ? 'btn-secondary' : 'btn-primary'"
        :disabled="busy"
        @click="toggle"
      >
        {{ published ? t('admin.knowledge.unpublish') : t('admin.knowledge.publish') }}
      </button>
    </div>
    <p class="mt-2 text-sm text-gray-400">
      {{ t('admin.knowledge.saveFirst') }}
    </p>
    <div aria-live="polite">
      <p
        v-if="error"
        role="alert"
        class="mt-3 rounded bg-red-950 p-2 text-red-200"
      >
        {{ error }}
      </p>
    </div>
    <template v-if="review?.findings.length">
      <h3 class="mt-3 font-medium">
        {{ t('admin.knowledge.findings', review.findings.length) }}
      </h3>
      <ul class="mt-1 list-disc pl-5 text-sm text-red-200">
        <li
          v-for="(finding, index) in review.findings"
          :key="index"
        >
          {{ describe(finding) }}
        </li>
      </ul>
    </template>
    <p
      v-else-if="review"
      class="mt-3 text-sm text-green-300"
    >
      {{ t('admin.knowledge.clean') }}
    </p>
  </section>
</template>

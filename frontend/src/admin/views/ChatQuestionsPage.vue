<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'

import { chatQuestionsApi } from '@/api'
import type { AskedQuestion, ChatMode, ChatRating, QuestionOutcome } from '@/api/types'
import { CHAT_MODES, PERSONAS } from '@/chat/personas'
import { useErrorMessage } from '@/composables/useErrorMessage'
import { useLocale } from '@/composables/useLocale'

const PAGE_SIZE = 50
const OUTCOMES: QuestionOutcome[] = ['answered', 'declined', 'truncated', 'error', 'aborted']
const RATINGS: ChatRating[] = ['up', 'down']
const RATING_STYLES: Record<ChatRating, string> = {
  up: 'bg-green-900 text-green-100',
  down: 'bg-red-900 text-red-100',
}
const OUTCOME_STYLES: Record<QuestionOutcome, string> = {
  answered: 'bg-green-900 text-green-100',
  declined: 'bg-yellow-900 text-yellow-100',
  truncated: 'bg-orange-900 text-orange-100',
  error: 'bg-red-900 text-red-100',
  aborted: 'bg-gray-800 text-gray-200',
}

const { t } = useI18n()
const { locale } = useLocale()
const errorMessage = useErrorMessage()

const outcome = ref<QuestionOutcome | ''>('')
const mode = ref<ChatMode | ''>('')
const rating = ref<ChatRating | ''>('')
const flaggedOnly = ref(false)
const items = ref<AskedQuestion[]>([])
const total = ref(0)
const loading = ref(false)
const error = ref('')

const hasMore = computed(() => items.value.length < total.value)
const dateFormat = computed(
  () => new Intl.DateTimeFormat(locale.value, { dateStyle: 'short', timeStyle: 'short' }),
)

async function load(append = false): Promise<void> {
  loading.value = true
  error.value = ''
  try {
    const page = await chatQuestionsApi.list({
      outcome: outcome.value || undefined,
      mode: mode.value || undefined,
      rating: rating.value || undefined,
      flagged: flaggedOnly.value || undefined,
      limit: PAGE_SIZE,
      offset: append ? items.value.length : 0,
    })
    items.value = append ? [...items.value, ...page.items] : page.items
    total.value = page.total
  } catch (cause) {
    error.value = errorMessage(cause)
  } finally {
    loading.value = false
  }
}

watch([outcome, mode, rating, flaggedOnly], () => load())
onMounted(() => load())
</script>

<template>
  <section>
    <h1 class="mb-1 text-2xl font-bold">
      {{ t('admin.questions.title') }}
    </h1>
    <p class="mb-4 text-sm text-gray-400">
      {{ t('admin.questions.intro') }}
    </p>

    <div class="mb-4 flex flex-wrap items-end gap-3 text-sm">
      <label class="flex flex-col gap-1">
        {{ t('admin.questions.outcome') }}
        <select
          v-model="outcome"
          class="admin-input py-1"
        >
          <option value="">{{ t('admin.questions.all') }}</option>
          <option
            v-for="value in OUTCOMES"
            :key="value"
            :value="value"
          >
            {{ t(`admin.questions.outcomes.${value}`) }}
          </option>
        </select>
      </label>
      <label class="flex flex-col gap-1">
        {{ t('admin.questions.persona') }}
        <select
          v-model="mode"
          class="admin-input py-1"
        >
          <option value="">{{ t('admin.questions.all') }}</option>
          <option
            v-for="value in CHAT_MODES"
            :key="value"
            :value="value"
          >
            {{ PERSONAS[value].name }}
          </option>
        </select>
      </label>
      <label class="flex flex-col gap-1">
        {{ t('admin.questions.rating') }}
        <select
          v-model="rating"
          class="admin-input py-1"
        >
          <option value="">{{ t('admin.questions.all') }}</option>
          <option
            v-for="value in RATINGS"
            :key="value"
            :value="value"
          >
            {{ t(`admin.questions.ratings.${value}`) }}
          </option>
        </select>
      </label>
      <label class="flex items-center gap-2 pb-1">
        <input
          v-model="flaggedOnly"
          type="checkbox"
        >
        {{ t('admin.questions.flaggedOnly') }}
      </label>
      <span
        v-if="!loading || items.length"
        class="pb-1 text-gray-400"
      >{{ t('admin.questions.count', total) }}</span>
    </div>

    <p
      v-if="error"
      role="alert"
      class="mb-4 rounded bg-red-950 p-2 text-red-200"
    >
      {{ error }}
    </p>
    <p
      v-if="loading && !items.length"
      role="status"
    >
      {{ t('state.loading') }}
    </p>
    <p
      v-else-if="!items.length && !error"
      class="text-gray-400"
    >
      {{ t('admin.questions.empty') }}
    </p>

    <ul
      v-else
      class="divide-y divide-gray-800 rounded border border-gray-800"
    >
      <li
        v-for="item in items"
        :key="item.id"
        class="p-3"
      >
        <div class="mb-1 flex flex-wrap items-center gap-2 text-xs text-gray-400">
          <time :datetime="item.created_at">{{ dateFormat.format(new Date(item.created_at)) }}</time>
          <span class="rounded bg-gray-800 px-2 py-0.5 text-gray-200">{{ PERSONAS[item.mode].name }}</span>
          <span class="uppercase">{{ item.locale }}</span>
          <span
            class="rounded px-2 py-0.5"
            :class="OUTCOME_STYLES[item.outcome]"
          >
            {{ t(`admin.questions.outcomes.${item.outcome}`) }}<template v-if="item.decline_reason"> · {{ item.decline_reason }}</template>
          </span>
          <span
            v-if="item.flagged"
            class="rounded bg-red-700 px-2 py-0.5 font-semibold text-white"
            :title="t('admin.questions.flaggedHint')"
          >{{ t('admin.questions.flagged') }}</span>
          <span
            v-if="item.rating"
            class="rounded px-2 py-0.5"
            :class="RATING_STYLES[item.rating]"
          >{{ t(`admin.questions.ratings.${item.rating}`) }}</span>
          <span>{{ (item.latency_ms / 1000).toFixed(1) }} s</span>
          <span v-if="item.tools.length">{{ item.tools.join(', ') }}</span>
        </div>
        <p class="font-medium text-white">
          {{ item.question }}
        </p>
        <details
          v-if="item.answer"
          class="mt-1 text-sm text-gray-300"
        >
          <summary class="cursor-pointer text-gray-400">
            {{ t('admin.questions.answer') }}
          </summary>
          <p class="mt-1 whitespace-pre-line">
            {{ item.answer }}
          </p>
        </details>
      </li>
    </ul>

    <button
      v-if="hasMore"
      type="button"
      class="btn-secondary mt-4"
      :disabled="loading"
      @click="load(true)"
    >
      {{ t('admin.questions.more') }}
    </button>
  </section>
</template>

<script setup lang="ts">
import { useI18n } from 'vue-i18n'

import type { ChatApi } from '@/api/chat'
import type { ChatRating } from '@/api/types'
import type { ChatMessage } from '@/composables/useChat'
import { useChatStore } from '@/stores/chat'

const props = defineProps<{ message: ChatMessage; api?: ChatApi }>()

const { t } = useI18n()
const chat = useChatStore()

const options: { rating: ChatRating; flip: boolean }[] = [
  { rating: 'up', flip: false },
  { rating: 'down', flip: true },
]

function rate(rating: ChatRating): void {
  void chat.rate(props.message, rating, props.api)
}
</script>

<template>
  <div class="mt-2 flex items-center gap-1 text-sm text-gray-400">
    <span class="mr-1">{{ t('chat.feedback.prompt') }}</span>
    <button
      v-for="option in options"
      :key="option.rating"
      type="button"
      :aria-pressed="message.rating === option.rating"
      :aria-label="t(`chat.feedback.${option.rating}`)"
      :title="t(`chat.feedback.${option.rating}`)"
      :data-rating="option.rating"
      class="rounded p-1 hover:bg-white/5 hover:text-white"
      :class="message.rating === option.rating ? 'text-accent' : ''"
      @click="rate(option.rating)"
    >
      <svg
        aria-hidden="true"
        viewBox="0 0 24 24"
        width="16"
        height="16"
        fill="none"
        stroke="currentColor"
        stroke-width="2"
        stroke-linecap="round"
        stroke-linejoin="round"
        :class="option.flip ? 'rotate-180' : ''"
      >
        <path d="M7 10v12" />
        <path d="M15 5.88 14 10h5.83a2 2 0 0 1 1.92 2.56l-2.33 8A2 2 0 0 1 17.5 22H4a2 2 0 0 1-2-2v-8a2 2 0 0 1 2-2h2.76a2 2 0 0 0 1.79-1.11L12 2a3.13 3.13 0 0 1 3 3.88Z" />
      </svg>
    </button>
    <span
      role="status"
      class="ml-1"
    >{{ message.rating ? t('chat.feedback.thanks') : '' }}</span>
  </div>
</template>

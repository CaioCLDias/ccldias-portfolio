<script setup lang="ts">
import { useI18n } from 'vue-i18n'

import { CHAT_MODES, PERSONAS } from '@/chat/personas'
import { useChatStore } from '@/stores/chat'

const { t } = useI18n()
const chat = useChatStore()
</script>

<template>
  <div
    role="group"
    :aria-label="t('chat.persona')"
    class="inline-flex shrink-0 rounded-full border border-gray-700 p-0.5 font-mono text-xs"
  >
    <button
      v-for="mode in CHAT_MODES"
      :key="mode"
      type="button"
      :aria-pressed="chat.mode === mode"
      class="rounded-full px-3 py-1 transition-colors"
      :class="chat.mode === mode ? 'bg-accent text-accent-ink' : 'text-gray-300 hover:text-white'"
      @click="chat.setMode(mode)"
    >
      {{ PERSONAS[mode].name }}
    </button>
  </div>
</template>

<script setup lang="ts">
import { onBeforeUnmount, onMounted, ref, useId } from 'vue'
import { useI18n } from 'vue-i18n'

import type { ChatApi } from '@/api/chat'
import ChatConversation from '@/components/chat/ChatConversation.vue'
import ChatPersonaSwitch from '@/components/chat/ChatPersonaSwitch.vue'
import { useChatStore } from '@/stores/chat'

defineProps<{ api?: ChatApi }>()

const { t } = useI18n()
const chat = useChatStore()
const id = useId()
const section = ref<HTMLElement>()
let observer: IntersectionObserver | undefined

/** While this section is on screen, the floating launcher stays hidden. */
onMounted(() => {
  if (typeof IntersectionObserver === 'undefined' || !section.value) return
  observer = new IntersectionObserver(([entry]) => {
    chat.inlineVisible = entry?.isIntersecting ?? false
  })
  observer.observe(section.value)
})

onBeforeUnmount(() => {
  observer?.disconnect()
  chat.inlineVisible = false
})
</script>

<template>
  <section
    ref="section"
    class="rounded-lg border border-surface-line bg-surface-raised p-4 md:p-6"
    :aria-labelledby="`${id}-title`"
  >
    <div class="flex flex-wrap items-start justify-between gap-3">
      <div>
        <h2
          :id="`${id}-title`"
          class="mb-1 text-3xl font-bold text-gray-50"
        >
          <span
            aria-hidden="true"
            class="mr-2 font-mono font-normal text-accent"
          >&gt;</span>{{ t('chat.title') }}<span
            aria-hidden="true"
            class="terminal-cursor"
          >▍</span>
        </h2>
        <p class="text-gray-300">
          {{ t('chat.intro') }}
        </p>
        <p class="mt-1 text-sm text-gray-400">
          {{ t('chat.notice') }}
        </p>
      </div>
      <ChatPersonaSwitch />
    </div>
    <ChatConversation
      :api="api"
      class="mt-4"
    />
  </section>
</template>

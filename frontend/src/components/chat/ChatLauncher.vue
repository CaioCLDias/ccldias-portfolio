<script setup lang="ts">
import { computed, defineAsyncComponent, nextTick, ref, useId, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { useRoute } from 'vue-router'

import { PERSONAS } from '@/chat/personas'
import ChatPersonaSwitch from '@/components/chat/ChatPersonaSwitch.vue'
import { useChatStore } from '@/stores/chat'

const ChatConversation = defineAsyncComponent(() => import('@/components/chat/ChatConversation.vue'))

const { t } = useI18n()
const route = useRoute()
const chat = useChatStore()
const id = useId()
const launcher = ref<HTMLButtonElement>()
const panel = ref<HTMLElement>()
const conversation = ref<{ focus: () => void }>()
const persona = computed(() => PERSONAS[chat.mode])
const hidden = computed(() => chat.inlineVisible && !chat.panelOpen)

async function open(): Promise<void> {
  if (route.name === 'resume') chat.suggestMode('interview')
  chat.panelOpen = true
  await nextTick()
  conversation.value?.focus()
}

async function close(): Promise<void> {
  chat.panelOpen = false
  await nextTick()
  launcher.value?.focus()
}

/** Keeps Tab inside the open panel and closes it with Escape. */
function onKeydown(event: KeyboardEvent): void {
  if (event.key === 'Escape') {
    event.preventDefault()
    void close()
    return
  }
  if (event.key !== 'Tab' || !panel.value) return
  const focusable = panel.value.querySelectorAll<HTMLElement>(
    'button:not([disabled]), textarea, a[href], [tabindex]:not([tabindex="-1"])',
  )
  const first = focusable[0]
  const last = focusable[focusable.length - 1]
  if (event.shiftKey && document.activeElement === first) {
    event.preventDefault()
    last?.focus()
  } else if (!event.shiftKey && document.activeElement === last) {
    event.preventDefault()
    first?.focus()
  }
}

watch(
  () => route.fullPath,
  () => {
    if (chat.panelOpen) chat.panelOpen = false
  },
)
</script>

<template>
  <div class="print:hidden">
    <button
      v-show="!chat.panelOpen && !hidden"
      ref="launcher"
      type="button"
      :aria-label="t('chat.open', { name: persona.name })"
      aria-haspopup="dialog"
      class="chat-launcher fixed z-40 h-16 w-16 overflow-hidden rounded-full border border-surface-line bg-surface-raised shadow-lg transition-transform hover:scale-105 focus-visible:outline focus-visible:outline-2 focus-visible:outline-accent"
      @click="open"
    >
      <img
        :src="persona.avatar"
        alt=""
        width="64"
        height="64"
        class="h-full w-full scale-125 object-cover object-[50%_60%]"
      >
    </button>

    <div
      v-if="chat.panelOpen"
      ref="panel"
      role="dialog"
      aria-modal="true"
      :aria-labelledby="`${id}-title`"
      class="chat-panel fixed z-50 flex flex-col border border-surface-line bg-surface-raised p-4 shadow-2xl"
      @keydown="onKeydown"
    >
      <div class="mb-3 flex items-center gap-3">
        <img
          :src="persona.avatar"
          alt=""
          width="44"
          height="44"
          class="h-11 w-11"
        >
        <div class="min-w-0 flex-1">
          <h2
            :id="`${id}-title`"
            class="font-bold text-gray-50"
          >
            <span
              aria-hidden="true"
              class="mr-1 font-mono font-normal text-accent"
            >&gt;</span>{{ persona.name }}
          </h2>
          <p class="truncate text-xs text-gray-400">
            {{ t(`chat.personas.${chat.mode}.tagline`) }}
          </p>
        </div>
        <ChatPersonaSwitch />
        <button
          type="button"
          class="rounded p-1 text-gray-400 hover:text-white"
          :aria-label="t('chat.close')"
          @click="close"
        >
          <svg
            aria-hidden="true"
            viewBox="0 0 24 24"
            class="h-5 w-5"
            fill="none"
            stroke="currentColor"
            stroke-width="2"
          ><path d="M6 6l12 12M18 6L6 18" /></svg>
        </button>
      </div>
      <p class="mb-3 text-xs text-gray-400">
        {{ t('chat.notice') }}
      </p>
      <ChatConversation
        ref="conversation"
        fill
      />
    </div>
  </div>
</template>

<style scoped>
.chat-launcher {
  right: max(1rem, env(safe-area-inset-right));
  bottom: max(1rem, env(safe-area-inset-bottom));
}

.chat-panel {
  inset: 0;
  padding-bottom: max(1rem, env(safe-area-inset-bottom));
}

@media (min-width: 640px) {
  .chat-panel {
    inset: auto 1.5rem 1.5rem auto;
    width: 26rem;
    height: min(40rem, calc(100vh - 3rem));
    border-radius: 0.75rem;
  }
}
</style>

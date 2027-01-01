<script setup lang="ts">
import { computed, nextTick, ref, useId } from 'vue'
import { useI18n } from 'vue-i18n'
import type { RouteLocationRaw } from 'vue-router'

import { MAX_QUESTION_LENGTH, type ChatApi } from '@/api/chat'
import type { ChatSource } from '@/api/types'
import { PERSONAS } from '@/chat/personas'
import type { ChatMessage } from '@/composables/useChat'
import { useErrorMessage } from '@/composables/useErrorMessage'
import { useLocale } from '@/composables/useLocale'
import { useChatStore } from '@/stores/chat'

import AnswerFeedback from './AnswerFeedback.vue'
import TypingIndicator from './TypingIndicator.vue'

const props = defineProps<{
  api?: ChatApi
  /** Fills its container (the floating panel) instead of growing with the page. */
  fill?: boolean
}>()

const { t } = useI18n()
const errorMessage = useErrorMessage()
const { locale } = useLocale()
const chat = useChatStore()

const id = useId()
const draft = ref('')
const input = ref<HTMLTextAreaElement>()
const log = ref<HTMLElement>()
const persona = computed(() => PERSONAS[chat.mode])
const suggestions = computed(() => [t('chat.q1'), t('chat.q2'), t('chat.q3'), t('chat.q4')])
const canSend = computed(() => !chat.busy && draft.value.trim().length > 0)

async function send(question = draft.value): Promise<void> {
  if (chat.busy || !question.trim()) return
  draft.value = ''
  const done = chat.ask(question, { locale: locale.value, mode: chat.mode, api: props.api })
  await scrollToEnd()
  await done
  await scrollToEnd()
  input.value?.focus()
}

function onKeydown(event: KeyboardEvent): void {
  if (event.key === 'Enter' && !event.shiftKey && !event.isComposing) {
    event.preventDefault()
    void send()
  }
}

async function scrollToEnd(): Promise<void> {
  await nextTick()
  log.value?.scrollTo?.({ top: log.value.scrollHeight })
}

function sourceLink(source: ChatSource): RouteLocationRaw | undefined {
  if (source.kind === 'case') return undefined
  if (source.kind === 'project') return { name: 'project', params: { slug: source.ref } }
  if (source.kind === 'resume') return { name: 'resume' }
  return { name: 'about' }
}

function statusNote(message: ChatMessage): string | undefined {
  if (message.status === 'stopped') return t('chat.stopped')
  if (message.status === 'truncated') return t('chat.truncated')
  if (message.status !== 'error') return undefined
  return message.error?.code === 'rate_limited'
    ? t('chat.rateLimited')
    : errorMessage(message.error)
}

const RATEABLE = new Set<ChatMessage['status']>(['answered', 'declined', 'truncated'])

function canRate(message: ChatMessage): boolean {
  return message.role === 'assistant' && Boolean(message.feedbackToken) && RATEABLE.has(message.status)
}

function focus(): void {
  input.value?.focus()
}

defineExpose({ focus })
</script>

<template>
  <div :class="fill ? 'flex min-h-0 flex-1 flex-col' : ''">
    <div
      ref="log"
      :class="fill ? 'min-h-0 flex-1 overflow-y-auto pr-1' : 'max-h-96 overflow-y-auto pr-1'"
    >
      <div class="flex items-start gap-3">
        <img
          :src="persona.avatar"
          alt=""
          width="40"
          height="40"
          class="h-10 w-10 shrink-0"
        >
        <p class="rounded-lg bg-surface px-3 py-2 leading-relaxed text-gray-200">
          {{ t(`chat.personas.${chat.mode}.greeting`) }}
        </p>
      </div>

      <ol
        v-if="chat.messages.length"
        role="log"
        aria-live="polite"
        :aria-label="t('chat.title')"
        class="mt-3 space-y-3"
      >
        <li
          v-for="message in chat.messages"
          :key="message.id"
          :aria-busy="message.status === 'streaming'"
          :class="message.role === 'user' ? 'ml-4 border border-accent/30 bg-accent/10 md:ml-8' : 'mr-4 bg-surface md:mr-8'"
          class="rounded-lg px-3 py-3 md:px-4"
        >
          <p class="mb-1 flex items-center gap-2 text-xs font-semibold uppercase tracking-wide text-gray-400">
            <img
              v-if="message.role === 'assistant'"
              :src="PERSONAS[message.mode].avatar"
              alt=""
              width="20"
              height="20"
              class="h-5 w-5"
            >
            {{ message.role === 'user' ? t('chat.you') : PERSONAS[message.mode].name }}
          </p>
          <p
            v-if="message.text"
            class="whitespace-pre-line leading-relaxed [overflow-wrap:anywhere]"
          >
            {{ message.text }}
          </p>
          <TypingIndicator v-else-if="message.status === 'streaming'" />
          <p
            v-if="statusNote(message)"
            class="mt-1 text-sm"
            :class="message.status === 'error' ? 'text-red-300' : 'text-gray-400'"
          >
            {{ statusNote(message) }}
          </p>
          <div
            v-if="message.sources.length"
            class="mt-2 text-sm"
          >
            <span class="text-gray-400">{{ t('chat.sources') }}:</span>
            <ul class="inline">
              <li
                v-for="source in message.sources"
                :key="source.kind + source.ref"
                class="ml-2 inline"
              >
                <RouterLink
                  v-if="sourceLink(source)"
                  :to="sourceLink(source)!"
                  class="link"
                >
                  {{ source.label }}
                </RouterLink>
                <span v-else>{{ source.label }}</span>
              </li>
            </ul>
          </div>
          <AnswerFeedback
            v-if="canRate(message)"
            :message="message"
            :api="api"
          />
        </li>
      </ol>

      <div
        v-else
        class="mt-4"
      >
        <h3 class="sr-only">
          {{ t('chat.suggestions') }}
        </h3>
        <ul class="flex flex-wrap gap-2">
          <li
            v-for="suggestion in suggestions"
            :key="suggestion"
          >
            <button
              type="button"
              class="rounded-full border border-gray-600 px-3 py-1 text-sm text-gray-200 hover:border-accent hover:text-white"
              @click="send(suggestion)"
            >
              {{ suggestion }}
            </button>
          </li>
        </ul>
      </div>
    </div>

    <form
      class="mt-4"
      @submit.prevent="send()"
    >
      <label
        :for="`${id}-input`"
        class="sr-only"
      >{{ t('chat.label') }}</label>
      <textarea
        :id="`${id}-input`"
        ref="input"
        v-model="draft"
        rows="2"
        :maxlength="MAX_QUESTION_LENGTH"
        :placeholder="t('chat.placeholder', { name: persona.name })"
        :aria-describedby="`${id}-hint ${id}-counter`"
        class="admin-input resize-none"
        @keydown="onKeydown"
      />
      <div class="mt-2 flex flex-wrap items-center justify-between gap-2">
        <p class="text-xs text-gray-400">
          <span :id="`${id}-hint`">{{ t('chat.hint') }}</span>
          <span
            :id="`${id}-counter`"
            class="ml-2"
          >{{ t('chat.counter', { count: draft.length, max: MAX_QUESTION_LENGTH }) }}</span>
        </p>
        <div class="flex items-center gap-2">
          <button
            v-if="chat.messages.length && !chat.busy"
            type="button"
            class="btn-secondary"
            @click="chat.clear()"
          >
            {{ t('chat.newConversation') }}
          </button>
          <button
            v-if="chat.busy"
            type="button"
            class="btn-secondary"
            @click="chat.stop()"
          >
            {{ t('chat.stop') }}
          </button>
          <button
            v-else
            type="submit"
            class="btn-primary"
            :disabled="!canSend"
          >
            {{ t('chat.send') }}
          </button>
        </div>
      </div>
    </form>
  </div>
</template>

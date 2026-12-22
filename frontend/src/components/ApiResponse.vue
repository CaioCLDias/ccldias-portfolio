<script setup lang="ts">
import { computed } from 'vue'

import { jsonTokens, type JsonTokenKind } from '@/utils/json'

/** A request and its JSON answer, drawn like a terminal. Purely decorative. */
const props = defineProps<{ request: string; body: unknown }>()

const tokens = computed(() => jsonTokens(props.body))
const colour: Record<JsonTokenKind, string> = {
  key: 'text-accent',
  string: 'text-emerald-300',
  number: 'text-sky-300',
  literal: 'text-sky-300',
  punctuation: 'text-gray-500',
}
</script>

<template>
  <div
    aria-hidden="true"
    class="overflow-hidden rounded-lg border border-surface-line bg-surface-raised/80 font-mono text-xs shadow-lg backdrop-blur sm:text-sm"
  >
    <div class="flex items-center gap-2 border-b border-surface-line px-3 py-2 text-gray-400">
      <span class="h-2.5 w-2.5 rounded-full bg-gray-700" />
      <span class="h-2.5 w-2.5 rounded-full bg-gray-700" />
      <span class="h-2.5 w-2.5 rounded-full bg-gray-700" />
      <span class="ml-2 truncate"><span class="text-accent">GET</span> {{ request }}</span>
      <span class="ml-auto shrink-0 text-emerald-300">200 OK</span>
    </div>
    <pre class="overflow-x-auto p-3 leading-relaxed"><span
      v-for="(token, index) in tokens"
      :key="index"
      :class="colour[token.kind]"
    >{{ token.text }}</span></pre>
  </div>
</template>

<script setup lang="ts">
import { computed } from 'vue'

import { jsonTokens, type JsonTokenKind } from '@/utils/json'

/**
 * Shows `text` as a line of code, `name = value`. The code is decoration: screen readers hear
 * only `text`.
 */
const props = defineProps<{ name: string; value: unknown; text: string }>()

const tokens = computed(() => jsonTokens(props.value))
const colour: Record<JsonTokenKind, string> = {
  key: 'text-accent',
  string: 'text-accent',
  number: 'text-sky-300',
  literal: 'text-sky-300',
  punctuation: 'text-gray-500',
}
</script>

<template>
  <p class="font-mono">
    <span class="sr-only">{{ text }}</span>
    <span aria-hidden="true"><span class="text-gray-400">{{ name }}</span><span class="text-gray-500"> = </span><span
      v-for="(token, index) in tokens"
      :key="index"
      :class="colour[token.kind]"
    >{{ token.text }}</span></span>
  </p>
</template>

<script setup lang="ts">
import { computed } from 'vue'

import { paragraphs } from '@/utils/text'

const props = defineProps<{ text: string }>()
const blocks = computed(() => paragraphs(props.text))
</script>

<template>
  <div class="space-y-4 leading-relaxed">
    <p
      v-for="(block, index) in blocks"
      :key="index"
      class="whitespace-pre-line"
    >
      {{ block }}
    </p>
  </div>
</template>

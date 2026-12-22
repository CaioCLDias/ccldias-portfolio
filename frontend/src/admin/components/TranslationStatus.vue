<script setup lang="ts">
import { useI18n } from 'vue-i18n'

import type { Translation } from '@/api/types'

defineProps<{ translation?: Translation }>()
defineEmits<{ review: [id: number] }>()
const { t } = useI18n()
</script>

<template>
  <span
    v-if="translation?.source === 'machine'"
    class="flex items-center gap-2 text-xs"
  >
    <span
      class="rounded px-2 py-0.5 font-semibold"
      :class="translation.reviewed ? 'bg-green-900 text-green-100' : 'bg-yellow-300 text-black'"
    >
      {{ translation.reviewed ? t('admin.editor.reviewed') : t('admin.editor.machine') }}
    </span>
    <button
      v-if="!translation.reviewed"
      type="button"
      class="rounded border border-yellow-300 px-2 py-0.5 text-yellow-200 hover:bg-yellow-300/10"
      @click="$emit('review', translation.id)"
    >
      {{ t('admin.editor.review') }}
    </button>
  </span>
</template>

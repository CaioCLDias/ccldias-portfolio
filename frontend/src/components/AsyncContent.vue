<script setup lang="ts">
import { useI18n } from 'vue-i18n'

defineProps<{ loading: boolean; error?: unknown; ready: boolean }>()
defineEmits<{ retry: [] }>()
const { t } = useI18n()
</script>

<template>
  <slot v-if="ready" />
  <div
    v-else-if="error"
    role="alert"
    class="py-16 text-center"
  >
    <p class="mb-4 text-gray-200">
      {{ t('state.error') }}
    </p>
    <button
      type="button"
      class="btn-primary"
      @click="$emit('retry')"
    >
      {{ t('state.retry') }}
    </button>
  </div>
  <p
    v-else-if="loading"
    role="status"
    aria-live="polite"
    class="py-16 text-center text-gray-300"
  >
    {{ t('state.loading') }}
  </p>
</template>

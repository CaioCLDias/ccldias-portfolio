<script setup lang="ts">
import { useI18n } from 'vue-i18n'

import { useLocale } from '@/composables/useLocale'
import { SUPPORTED_LOCALES } from '@/i18n/locale'

const { t } = useI18n()
const { locale, setLocale } = useLocale()
</script>

<template>
  <div
    role="group"
    :aria-label="t('language.label')"
    class="flex rounded border border-surface-line text-sm"
  >
    <button
      v-for="option in SUPPORTED_LOCALES"
      :key="option"
      type="button"
      class="px-2 py-1 uppercase focus-visible:outline focus-visible:outline-2 focus-visible:outline-accent"
      :class="option === locale ? 'bg-accent text-accent-ink font-semibold' : 'text-gray-400 hover:text-gray-50'"
      :aria-pressed="option === locale"
      :title="t(`language.${option}`)"
      @click="setLocale(option)"
    >
      {{ option }}
    </button>
  </div>
</template>

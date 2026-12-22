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
    class="flex rounded border border-gray-600 text-sm"
  >
    <button
      v-for="option in SUPPORTED_LOCALES"
      :key="option"
      type="button"
      class="px-2 py-1 uppercase focus-visible:outline focus-visible:outline-2 focus-visible:outline-accent"
      :class="option === locale ? 'bg-accent text-black font-semibold' : 'text-gray-200 hover:bg-white/10'"
      :aria-pressed="option === locale"
      :title="t(`language.${option}`)"
      @click="setLocale(option)"
    >
      {{ option }}
    </button>
  </div>
</template>

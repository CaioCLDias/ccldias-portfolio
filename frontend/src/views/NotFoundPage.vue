<script setup lang="ts">
import { useI18n } from 'vue-i18n'

import { useDocumentMeta } from '@/composables/useDocumentMeta'

const { t } = useI18n()
useDocumentMeta(() => ({ title: t('notFound.title') }))
</script>

<template>
  <section class="py-16 text-center">
    <h1 class="mb-6 text-4xl font-bold">
      {{ t('notFound.title') }}
    </h1>
    <RouterLink
      to="/"
      class="btn-primary inline-block"
    >{{ t('notFound.back') }}</RouterLink>
  </section>
</template>

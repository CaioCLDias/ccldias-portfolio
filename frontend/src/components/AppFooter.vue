<script setup lang="ts">
import { useI18n } from 'vue-i18n'

const { t } = useI18n()
const year = new Date().getFullYear()
</script>

<template>
  <footer class="print:hidden mt-8 p-4 text-center text-sm text-gray-300">
    <img
      src="/favicon.ico"
      alt=""
      width="40"
      height="40"
      class="mx-auto mb-3 h-10 w-10 opacity-90"
    >
    <p>&copy; {{ year }} CCLDIAS. {{ t('footer.rights') }}</p>
  </footer>
</template>

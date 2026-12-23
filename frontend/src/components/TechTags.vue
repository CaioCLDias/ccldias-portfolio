<script setup lang="ts">
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'

const props = defineProps<{ technologies: string[]; limit?: number }>()
const { t } = useI18n()

const shown = computed(() => (props.limit ? props.technologies.slice(0, props.limit) : props.technologies))
const hidden = computed(() => props.technologies.length - shown.value.length)
</script>

<template>
  <ul
    v-if="technologies.length"
    class="flex flex-wrap gap-2"
    :aria-label="t('projects.technologies')"
  >
    <li
      v-for="tech in shown"
      :key="tech"
      class="code-tag"
    >
      {{ tech }}
    </li>
    <li
      v-if="hidden > 0"
      class="code-tag"
      :title="technologies.slice(shown.length).join(', ')"
    >
      +{{ hidden }}
    </li>
  </ul>
</template>

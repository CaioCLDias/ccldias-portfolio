<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useI18n } from 'vue-i18n'

import { adminApi } from '@/api'
import type { ContentItem } from '@/api/types'
import { useLocale } from '@/composables/useLocale'

import { itemLabel } from '../editor'
import { findResource } from '../resources'

/** Picks one item of another resource and stores its id; empty means "none". */
const props = defineProps<{ id: string; source: string; describedBy?: string }>()
const model = defineModel<number | null>({ required: true })
const { t } = useI18n()
const { locale } = useLocale()

const items = ref<ContentItem[]>([])
const failed = ref(false)
const resource = computed(() => findResource(props.source))

onMounted(async () => {
  try {
    items.value = await adminApi.list(props.source)
  } catch {
    failed.value = true
  }
})
</script>

<template>
  <select
    :id="id"
    v-model="model"
    class="admin-input"
    :aria-describedby="describedBy"
    :disabled="failed"
  >
    <option :value="null">
      {{ t('admin.editor.noReference') }}
    </option>
    <option
      v-for="item in items"
      :key="item.id"
      :value="item.id"
    >
      {{ resource ? itemLabel(resource, item, locale) : `#${item.id}` }}
    </option>
  </select>
</template>

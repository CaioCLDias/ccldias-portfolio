<script setup lang="ts">
import { computed, ref } from 'vue'
import { useI18n } from 'vue-i18n'

import type { MediaItem } from '@/api/types'
import { useErrorMessage } from '@/composables/useErrorMessage'

import { ACCEPTED_TYPES, useMediaLibrary } from '../composables/useMediaLibrary'

/**
 * An image field: upload a file, pick one from the library or paste a URL. The value is always
 * the image's public URL (or null), so the content API stays unaware of the library.
 */
const props = defineProps<{ id: string; describedBy?: string }>()
const model = defineModel<string | null>({ required: true })
const { t } = useI18n()
const errorMessage = useErrorMessage()
const library = useMediaLibrary()
const { items, loaded, busy, error } = library
const open = ref(false)

const url = computed({
  get: () => model.value ?? '',
  set: (value: string) => (model.value = value.trim() === '' ? null : value),
})

async function onFile(event: Event): Promise<void> {
  const input = event.target as HTMLInputElement
  const file = input.files?.[0]
  input.value = ''
  if (!file) return
  const created = await library.upload(file)
  if (created) model.value = created.url
}

async function toggleLibrary(): Promise<void> {
  open.value = !open.value
  if (open.value && !loaded.value) await library.load()
}

async function remove(item: MediaItem): Promise<void> {
  if (!window.confirm(t('admin.media.confirmDelete'))) return
  await library.remove(item)
}
</script>

<template>
  <div class="space-y-2">
    <div class="flex items-start gap-3">
      <img
        v-if="model"
        :src="model"
        :alt="t('admin.media.preview')"
        class="h-20 w-20 shrink-0 rounded border border-surface-line object-cover"
      >
      <div
        v-else
        class="flex h-20 w-20 shrink-0 items-center justify-center rounded border border-dashed border-surface-line text-xs text-gray-400"
      >
        {{ t('admin.media.none') }}
      </div>
      <div class="min-w-0 flex-1 space-y-2">
        <input
          :id="props.id"
          v-model.lazy="url"
          type="url"
          class="admin-input"
          :placeholder="t('admin.media.urlPlaceholder')"
          :aria-describedby="describedBy"
        >
        <div class="flex flex-wrap gap-2 text-sm">
          <label class="btn-secondary cursor-pointer px-3 py-1 focus-within:ring-2 focus-within:ring-accent">
            {{ busy ? t('admin.media.working') : t('admin.media.upload') }}
            <input
              type="file"
              class="sr-only"
              :accept="ACCEPTED_TYPES"
              :disabled="busy"
              @change="onFile"
            >
          </label>
          <button
            type="button"
            class="btn-secondary px-3 py-1"
            :aria-expanded="open"
            :aria-controls="`${props.id}-library`"
            @click="toggleLibrary"
          >
            {{ t('admin.media.library') }}
          </button>
          <button
            v-if="model"
            type="button"
            class="btn-secondary px-3 py-1"
            @click="model = null"
          >
            {{ t('admin.media.clear') }}
          </button>
        </div>
        <p class="text-xs text-gray-400">
          {{ t('admin.media.hint') }}
        </p>
      </div>
    </div>

    <p
      v-if="error"
      role="alert"
      class="rounded bg-red-950 p-2 text-sm text-red-200"
    >
      {{ errorMessage(error) }}
    </p>

    <div
      v-if="open"
      :id="`${props.id}-library`"
      class="rounded border border-surface-line p-2"
    >
      <p
        v-if="loaded && !items.length"
        class="text-sm text-gray-400"
      >
        {{ t('admin.media.empty') }}
      </p>
      <ul class="grid grid-cols-3 gap-2 sm:grid-cols-4">
        <li
          v-for="item in items"
          :key="item.id"
          class="relative"
        >
          <button
            type="button"
            class="block w-full overflow-hidden rounded border-2"
            :class="item.url === model ? 'border-accent' : 'border-transparent'"
            :aria-pressed="item.url === model"
            :aria-label="t('admin.media.choose', { width: item.width, height: item.height })"
            @click="model = item.url"
          >
            <img
              :src="item.url"
              alt=""
              loading="lazy"
              class="aspect-square w-full object-cover"
            >
          </button>
          <button
            type="button"
            class="absolute right-1 top-1 rounded bg-black/70 px-1.5 text-xs text-red-200"
            :aria-label="t('admin.media.delete')"
            @click="remove(item)"
          >
            ✕
          </button>
        </li>
      </ul>
    </div>
  </div>
</template>

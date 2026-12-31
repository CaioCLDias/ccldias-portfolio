<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { useI18n } from 'vue-i18n'

import { adminApi, knowledgeApi } from '@/api'
import type { ContentItem, PublicationReview } from '@/api/types'
import { useErrorMessage } from '@/composables/useErrorMessage'
import { useLocale } from '@/composables/useLocale'

import { itemLabel, pendingReviews } from '../editor'
import type { ResourceDef } from '../resources'

const props = defineProps<{ resource: ResourceDef }>()
const { t } = useI18n()
const { locale } = useLocale()
const errorMessage = useErrorMessage()

const items = ref<ContentItem[]>([])
const reviews = ref(new Map<number, PublicationReview>())
const loading = ref(true)
const error = ref('')

async function load(): Promise<void> {
  loading.value = true
  error.value = ''
  try {
    const [loaded, published] = await Promise.all([
      adminApi.list(props.resource.path),
      props.resource.publication ? knowledgeApi.reviews() : Promise.resolve([]),
    ])
    items.value = loaded
    reviews.value = new Map(published.map((review) => [review.entry_id, review]))
  } catch (cause) {
    error.value = errorMessage(cause)
  } finally {
    loading.value = false
  }
}

async function remove(item: ContentItem): Promise<void> {
  const label = itemLabel(props.resource, item, locale.value)
  if (!window.confirm(t('admin.list.confirmDelete', { label }))) return
  try {
    await adminApi.remove(props.resource.path, item.id)
    items.value = items.value.filter((other) => other.id !== item.id)
  } catch (cause) {
    error.value = errorMessage(cause)
  }
}

function publicationState(item: ContentItem): 'visible' | 'hidden' | 'draft' | undefined {
  const review = reviews.value.get(item.id)
  if (!review) return undefined
  if (review.visible) return 'visible'
  return review.status === 'published' ? 'hidden' : 'draft'
}

onMounted(load)
</script>

<template>
  <section>
    <div class="mb-4 flex items-center justify-between">
      <h1 class="text-2xl font-bold">
        {{ t(`admin.resources.${resource.path}`) }}
      </h1>
      <RouterLink
        :to="{ name: 'admin-new', params: { resource: resource.path } }"
        class="btn-primary"
      >
        {{ t('admin.list.new') }}
      </RouterLink>
    </div>
    <p
      v-if="error"
      role="alert"
      class="mb-4 rounded bg-red-950 p-2 text-red-200"
    >
      {{ error }}
    </p>
    <p
      v-if="loading"
      role="status"
    >
      {{ t('state.loading') }}
    </p>
    <p
      v-else-if="!items.length && !error"
      class="text-gray-400"
    >
      {{ t('admin.list.empty') }}
    </p>
    <ul
      v-else
      class="divide-y divide-gray-800 rounded border border-gray-800"
    >
      <li
        v-for="item in items"
        :key="item.id"
        class="flex flex-wrap items-center justify-between gap-3 p-3"
      >
        <div class="min-w-0">
          <RouterLink
            :to="{ name: 'admin-edit', params: { resource: resource.path, id: item.id } }"
            class="link font-medium"
          >
            {{ itemLabel(resource, item, locale) }}
          </RouterLink>
          <span
            v-if="publicationState(item)"
            class="ml-2 rounded px-2 py-0.5 text-xs font-semibold"
            :class="{
              'bg-green-300 text-black': publicationState(item) === 'visible',
              'bg-red-300 text-black': publicationState(item) === 'hidden',
              'bg-gray-700 text-gray-100': publicationState(item) === 'draft',
            }"
          >{{ t(`admin.knowledge.states.${publicationState(item)}`) }}</span>
          <span
            v-if="pendingReviews(item)"
            class="ml-2 rounded bg-yellow-300 px-2 py-0.5 text-xs font-semibold text-black"
          >
            {{ t('admin.list.pendingReview', pendingReviews(item)) }}
          </span>
        </div>
        <div class="flex gap-2">
          <RouterLink
            :to="{ name: 'admin-edit', params: { resource: resource.path, id: item.id } }"
            class="btn-secondary py-1 text-sm"
          >
            {{ t('admin.list.edit') }}
          </RouterLink>
          <button
            type="button"
            class="rounded border border-red-400 px-3 py-1 text-sm text-red-200 hover:bg-red-950"
            @click="remove(item)"
          >
            {{ t('admin.list.delete') }}
          </button>
        </div>
      </li>
    </ul>
  </section>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { useRouter } from 'vue-router'

import { ApiError } from '@/api'
import { useErrorMessage } from '@/composables/useErrorMessage'
import { SUPPORTED_LOCALES } from '@/i18n/locale'

import FieldInput from '../components/FieldInput.vue'
import KnowledgePublication from '../components/KnowledgePublication.vue'
import TranslationStatus from '../components/TranslationStatus.vue'
import { useContentEditor } from '../composables/useContentEditor'
import { invalidFields, translationFor } from '../editor'
import type { ResourceDef } from '../resources'

const props = defineProps<{ resource: ResourceDef; id?: number }>()
const { t } = useI18n()
const router = useRouter()
const errorMessage = useErrorMessage()
const editor = useContentEditor(props.resource, props.id)
const { item, state, loading, saving, error, isNew } = editor
const saved = ref(false)
const revision = ref(0)

const fieldErrors = computed(() =>
  error.value instanceof ApiError ? invalidFields(error.value.details) : new Map<string, string>(),
)

async function submit(): Promise<void> {
  saved.value = false
  const wasNew = isNew.value
  if (!(await editor.save())) return
  saved.value = true
  revision.value += 1
  if (wasNew && item.value) {
    await router.replace({ name: 'admin-edit', params: { resource: props.resource.path, id: item.value.id } })
  }
}

onMounted(editor.load)
</script>

<template>
  <section>
    <RouterLink
      :to="{ name: 'admin-list', params: { resource: resource.path } }"
      class="link text-sm text-blue-300"
    >
      ← {{ t('admin.editor.cancel') }}
    </RouterLink>
    <h1 class="mb-4 mt-2 text-2xl font-bold">
      {{ isNew ? t('admin.editor.newTitle') : t('admin.editor.editTitle') }} · {{ t(`admin.resources.${resource.path}`) }}
    </h1>

    <p
      v-if="loading"
      role="status"
    >
      {{ t('state.loading') }}
    </p>
    <form
      v-else
      class="space-y-8"
      novalidate
      @submit.prevent="submit"
    >
      <fieldset class="grid gap-4 sm:grid-cols-2">
        <legend class="mb-2 text-lg font-semibold">
          {{ t('admin.editor.fields') }}
        </legend>
        <FieldInput
          v-for="field in resource.fields"
          :id="`field-${field.name}`"
          :key="field.name"
          v-model="state.fields[field.name]!"
          :field="field"
          :error="fieldErrors.get(field.name)"
          :class="{ 'sm:col-span-2': field.kind === 'image' }"
        />
      </fieldset>

      <fieldset>
        <legend class="mb-2 text-lg font-semibold">
          {{ t('admin.editor.texts') }}
        </legend>
        <div
          v-for="text in resource.texts"
          :key="text.name"
          class="mb-6"
        >
          <h2 class="mb-2 font-medium">
            {{ t(`admin.fields.${text.name}`) }}
          </h2>
          <div class="grid gap-4 md:grid-cols-2">
            <div
              v-for="locale in SUPPORTED_LOCALES"
              :key="locale"
            >
              <div class="mb-1 flex min-h-6 flex-wrap items-center justify-between gap-2">
                <label
                  :for="`text-${text.name}-${locale}`"
                  class="text-sm font-medium uppercase text-gray-300"
                >
                  {{ t(`language.${locale}`) }}
                </label>
                <TranslationStatus
                  :translation="translationFor(item, locale, text.name)"
                  @review="editor.review"
                />
              </div>
              <textarea
                v-if="text.multiline"
                :id="`text-${text.name}-${locale}`"
                v-model="state.texts[locale][text.name]"
                rows="6"
                class="admin-input"
                :lang="locale"
              />
              <input
                v-else
                :id="`text-${text.name}-${locale}`"
                v-model="state.texts[locale][text.name]"
                class="admin-input"
                :lang="locale"
              >
            </div>
          </div>
        </div>
      </fieldset>

      <div aria-live="polite">
        <p
          v-if="error"
          role="alert"
          class="rounded bg-red-950 p-2 text-red-200"
        >
          {{ errorMessage(error) }}<template v-if="fieldErrors.get('fields')">
            ({{ fieldErrors.get('fields') }})
          </template>
        </p>
        <p
          v-else-if="saved"
          class="rounded bg-green-950 p-2 text-green-200"
        >
          {{ t('admin.editor.saved') }}
        </p>
      </div>
      <button
        type="submit"
        class="btn-primary"
        :disabled="saving"
      >
        {{ saving ? t('admin.editor.saving') : t('admin.editor.save') }}
      </button>
    </form>
    <KnowledgePublication
      v-if="resource.publication && item"
      class="mt-8"
      :entry-id="item.id"
      :revision="revision"
    />
  </section>
</template>

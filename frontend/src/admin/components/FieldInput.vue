<script setup lang="ts">
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'

import type { FieldValue } from '@/api/types'

import type { FieldDef } from '../resources'

import ImagePicker from './ImagePicker.vue'
import ReferencePicker from './ReferencePicker.vue'

const props = defineProps<{ field: FieldDef; id: string; error?: string }>()
const model = defineModel<FieldValue>({ required: true })
const { t } = useI18n()

const inputType = computed(
  () => ({ text: 'text', email: 'email', url: 'url', date: 'date', number: 'number' })[
    props.field.kind as 'text'
  ] ?? 'text',
)
const listText = computed({
  get: () => (Array.isArray(model.value) ? model.value.join('\n') : ''),
  set: (value: string) => (model.value = value.split('\n')),
})
const textValue = computed({
  get: () => (model.value === null || model.value === undefined ? '' : String(model.value)),
  set: (value: string) => (model.value = props.field.kind === 'number' ? Number(value) : value),
})
const describedBy = computed(() => (props.error ? `${props.id}-error` : undefined))
const imageUrl = computed({
  get: () => (typeof model.value === 'string' ? model.value : null),
  set: (value: string | null) => (model.value = value),
})
const referenceId = computed({
  get: () => (typeof model.value === 'number' ? model.value : null),
  set: (value: number | null) => (model.value = value),
})
</script>

<template>
  <div>
    <label
      v-if="field.kind === 'boolean'"
      :for="id"
      class="flex items-center gap-2"
    >
      <input
        :id="id"
        v-model="model"
        type="checkbox"
        class="h-4 w-4"
      >
      {{ t(`admin.fields.${field.name}`) }}
    </label>
    <template v-else>
      <label
        :for="id"
        class="admin-label"
      >
        {{ t(`admin.fields.${field.name}`) }}<span
          v-if="field.required"
          aria-hidden="true"
        > *</span>
      </label>
      <select
        v-if="field.kind === 'select'"
        :id="id"
        v-model="model"
        class="admin-input"
        :required="field.required"
      >
        <option
          v-for="option in field.options"
          :key="option"
          :value="option"
        >
          {{ field.optionLabels ? t(`${field.optionLabels}.${option}`) : option }}
        </option>
      </select>
      <template v-else-if="field.kind === 'list'">
        <textarea
          :id="id"
          v-model="listText"
          rows="4"
          class="admin-input"
          :aria-describedby="`${id}-hint`"
        />
        <p
          :id="`${id}-hint`"
          class="text-xs text-gray-400"
        >
          {{ t('admin.editor.listHint') }}
        </p>
      </template>
      <ImagePicker
        v-else-if="field.kind === 'image'"
        :id="id"
        v-model="imageUrl"
        :described-by="describedBy"
      />
      <ReferencePicker
        v-else-if="field.kind === 'reference' && field.source"
        :id="id"
        v-model="referenceId"
        :source="field.source"
        :described-by="describedBy"
      />
      <input
        v-else
        :id="id"
        v-model="textValue"
        :type="inputType"
        class="admin-input"
        :required="field.required"
        :aria-invalid="!!error"
        :aria-describedby="describedBy"
        :min="field.kind === 'number' ? 0 : undefined"
      >
    </template>
    <p
      v-if="error"
      :id="`${id}-error`"
      class="mt-1 text-sm text-red-300"
    >
      {{ error }}
    </p>
  </div>
</template>

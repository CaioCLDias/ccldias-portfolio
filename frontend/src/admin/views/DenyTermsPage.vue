<script setup lang="ts">
import { onMounted, reactive, ref } from 'vue'
import { useI18n } from 'vue-i18n'

import { knowledgeApi } from '@/api'
import type { DenyTerm } from '@/api/types'
import { useErrorMessage } from '@/composables/useErrorMessage'

const { t } = useI18n()
const errorMessage = useErrorMessage()

const terms = ref<DenyTerm[]>([])
const loading = ref(true)
const saving = ref(false)
const error = ref('')
const form = reactive({ term: '', match_case: false, note: '' })

async function load(): Promise<void> {
  loading.value = true
  error.value = ''
  try {
    terms.value = await knowledgeApi.denyTerms()
  } catch (cause) {
    error.value = errorMessage(cause)
  } finally {
    loading.value = false
  }
}

async function add(): Promise<void> {
  saving.value = true
  error.value = ''
  try {
    await knowledgeApi.addDenyTerm({
      term: form.term,
      match_case: form.match_case,
      note: form.note.trim() || null,
    })
    Object.assign(form, { term: '', match_case: false, note: '' })
    await load()
  } catch (cause) {
    error.value = errorMessage(cause)
  } finally {
    saving.value = false
  }
}

async function remove(term: DenyTerm): Promise<void> {
  if (!window.confirm(t('admin.denyTerms.confirmDelete', { term: term.term }))) return
  try {
    await knowledgeApi.removeDenyTerm(term.id)
    terms.value = terms.value.filter((other) => other.id !== term.id)
  } catch (cause) {
    error.value = errorMessage(cause)
  }
}

onMounted(load)
</script>

<template>
  <section>
    <h1 class="text-2xl font-bold">
      {{ t('admin.denyTerms.title') }}
    </h1>
    <p class="mb-4 mt-1 text-sm text-gray-400">
      {{ t('admin.denyTerms.intro') }}
    </p>

    <form
      class="mb-6 grid gap-3 rounded border border-gray-800 p-4 sm:grid-cols-2"
      @submit.prevent="add"
    >
      <div>
        <label
          for="deny-term"
          class="admin-label"
        >{{ t('admin.denyTerms.term') }} *</label>
        <input
          id="deny-term"
          v-model="form.term"
          class="admin-input"
          required
          maxlength="120"
          autocomplete="off"
        >
      </div>
      <div>
        <label
          for="deny-note"
          class="admin-label"
        >{{ t('admin.denyTerms.note') }}</label>
        <input
          id="deny-note"
          v-model="form.note"
          class="admin-input"
          maxlength="200"
          autocomplete="off"
        >
      </div>
      <label class="flex items-center gap-2 sm:col-span-2">
        <input
          v-model="form.match_case"
          type="checkbox"
          class="h-4 w-4"
        >
        {{ t('admin.denyTerms.matchCase') }}
      </label>
      <div>
        <button
          type="submit"
          class="btn-primary"
          :disabled="saving || !form.term.trim()"
        >
          {{ t('admin.denyTerms.add') }}
        </button>
      </div>
    </form>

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
      v-else-if="!terms.length"
      class="text-gray-400"
    >
      {{ t('admin.denyTerms.empty') }}
    </p>
    <ul
      v-else
      class="divide-y divide-gray-800 rounded border border-gray-800"
    >
      <li
        v-for="term in terms"
        :key="term.id"
        class="flex flex-wrap items-center justify-between gap-3 p-3"
      >
        <div class="min-w-0">
          <span class="font-medium">{{ term.term }}</span>
          <span
            v-if="term.match_case"
            class="ml-2 rounded bg-gray-700 px-2 py-0.5 text-xs"
          >{{ t('admin.denyTerms.caseSensitive') }}</span>
          <p
            v-if="term.note"
            class="text-sm text-gray-400"
          >
            {{ term.note }}
          </p>
        </div>
        <button
          type="button"
          class="rounded border border-red-400 px-3 py-1 text-sm text-red-200 hover:bg-red-950"
          @click="remove(term)"
        >
          {{ t('admin.list.delete') }}
        </button>
      </li>
    </ul>
  </section>
</template>

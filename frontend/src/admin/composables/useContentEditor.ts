import { computed, ref, shallowRef } from 'vue'

import { adminApi } from '@/api'
import type { ContentItem } from '@/api/types'

import { planWrites, toEditorState, type EditorState } from '../editor'
import type { ResourceDef } from '../resources'

/** Loads one item into a form, saves only what changed, and reviews machine translations. */
export function useContentEditor(resource: ResourceDef, id?: number) {
  const item = shallowRef<ContentItem>()
  const initial = shallowRef<EditorState>(toEditorState(resource))
  const state = ref<EditorState>(toEditorState(resource))
  const loading = ref(false)
  const saving = ref(false)
  const error = ref<unknown>()

  const isNew = computed(() => item.value === undefined)

  function reset(next: ContentItem): void {
    item.value = next
    initial.value = toEditorState(resource, next)
    state.value = toEditorState(resource, next)
  }

  async function load(): Promise<void> {
    if (id === undefined) return
    loading.value = true
    error.value = undefined
    try {
      reset(await adminApi.get(resource.path, id))
    } catch (cause) {
      error.value = cause
    } finally {
      loading.value = false
    }
  }

  async function save(): Promise<boolean> {
    saving.value = true
    error.value = undefined
    try {
      let saved = item.value
      for (const write of planWrites(resource, initial.value, state.value)) {
        saved = saved
          ? await adminApi.update(resource.path, saved.id, write)
          : await adminApi.create(resource.path, write)
      }
      if (saved) reset(await adminApi.get(resource.path, saved.id))
      return true
    } catch (cause) {
      error.value = cause
      return false
    } finally {
      saving.value = false
    }
  }

  async function review(translationId: number): Promise<void> {
    const reviewed = await adminApi.review(translationId)
    if (!item.value) return
    reset({
      ...item.value,
      translations: item.value.translations.map((t) => (t.id === reviewed.id ? reviewed : t)),
    })
  }

  return { item, state, loading, saving, error, isNew, load, save, review }
}

import { defineStore } from 'pinia'
import { ref } from 'vue'

import type { ChatMode } from '@/api/types'
import { useChat } from '@/composables/useChat'

const MODE_KEY = 'chat-mode'

function storedMode(): ChatMode | null {
  try {
    const value = localStorage.getItem(MODE_KEY)
    return value === 'normal' || value === 'interview' ? value : null
  } catch {
    return null
  }
}

/** The one conversation shared by the inline chat on the Home and the floating panel. */
export const useChatStore = defineStore('chat', () => {
  const { messages, busy, ask, rate, stop, clear } = useChat()
  const mode = ref<ChatMode>(storedMode() ?? 'normal')
  const panelOpen = ref(false)
  const inlineVisible = ref(false)

  function setMode(next: ChatMode): void {
    mode.value = next
    try {
      localStorage.setItem(MODE_KEY, next)
    } catch {
      // Private mode or storage disabled: the choice lasts for this visit only.
    }
  }

  /** Pages for recruiters open in interview mode, unless the visitor already picked one. */
  function suggestMode(next: ChatMode): void {
    if (!storedMode() && !messages.value.length) mode.value = next
  }

  return { messages, busy, ask, rate, stop, clear, mode, setMode, suggestMode, panelOpen, inlineVisible }
})

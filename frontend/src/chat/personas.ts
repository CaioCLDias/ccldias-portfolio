import type { ChatMode } from '@/api/types'
import aurora from '@/assets/chat/aurora.webp'
import lua from '@/assets/chat/lua.webp'

export interface Persona {
  mode: ChatMode
  name: string
  avatar: string
}

/** Caio's two cats: Aurora (tabby) answers in normal mode, Lua (grey) in interview mode. */
export const PERSONAS: Record<ChatMode, Persona> = {
  normal: { mode: 'normal', name: 'Aurora', avatar: aurora },
  interview: { mode: 'interview', name: 'Lua', avatar: lua },
}

export const CHAT_MODES: ChatMode[] = ['normal', 'interview']

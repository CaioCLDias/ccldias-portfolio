/**
 * Reveals streamed text at a reading pace, so an answer appears as if typed even when the API
 * sends it in large pieces. The pace speeds up when text piles up, so the reveal never lags far
 * behind the stream.
 */

export type Scheduler = (callback: () => void) => () => void

export interface TypewriterOptions {
  /** Slowest pace, in characters per second. */
  charsPerSecond?: number
  /** Text still waiting is shown within about this many seconds. */
  catchUpSeconds?: number
  now?: () => number
  schedule?: Scheduler
  /** Show text as soon as it arrives (no typing). */
  instant?: boolean
}

const nextFrame: Scheduler = (callback) => {
  if (typeof requestAnimationFrame === 'function') {
    const id = requestAnimationFrame(() => callback())
    return () => cancelAnimationFrame(id)
  }
  const id = setTimeout(callback, 16)
  return () => clearTimeout(id)
}

export class Typewriter {
  private pending = ''
  private last = 0
  private carry = 0
  private cancelFrame: (() => void) | undefined
  private waiting: (() => void)[] = []
  private readonly charsPerSecond: number
  private readonly catchUpSeconds: number
  private readonly now: () => number
  private readonly schedule: Scheduler
  private readonly instant: boolean

  constructor(
    private readonly write: (text: string) => void,
    options: TypewriterOptions = {},
  ) {
    this.charsPerSecond = options.charsPerSecond ?? 80
    this.catchUpSeconds = options.catchUpSeconds ?? 1.5
    this.now = options.now ?? (() => performance.now())
    this.schedule = options.schedule ?? nextFrame
    this.instant = options.instant ?? false
  }

  push(text: string): void {
    if (!text) return
    if (this.instant) {
      this.write(text)
      return
    }
    this.pending += text
    if (this.cancelFrame) return
    this.last = this.now()
    this.carry = 0
    this.cancelFrame = this.schedule(() => this.tick())
  }

  /** Resolves once everything pushed so far is shown (or dropped by `cancel`). */
  drain(): Promise<void> {
    if (!this.pending) return Promise.resolve()
    return new Promise((resolve) => this.waiting.push(resolve))
  }

  /** Shows everything still waiting at once. */
  flush(): void {
    const rest = this.pending
    this.stop()
    if (rest) this.write(rest)
  }

  /** Drops what is still waiting; what was already shown stays. */
  cancel(): void {
    this.stop()
  }

  private tick(): void {
    const now = this.now()
    const seconds = Math.max(0, now - this.last) / 1000
    this.last = now
    const pace = Math.max(this.charsPerSecond, this.pending.length / this.catchUpSeconds)
    this.carry += seconds * pace
    const count = cutPoint(this.pending, Math.floor(this.carry))
    if (count > 0) {
      this.carry -= count
      const shown = this.pending.slice(0, count)
      this.pending = this.pending.slice(count)
      this.write(shown)
    }
    if (this.pending) {
      this.cancelFrame = this.schedule(() => this.tick())
    } else {
      this.stop()
    }
  }

  private stop(): void {
    this.cancelFrame?.()
    this.cancelFrame = undefined
    this.pending = ''
    const waiting = this.waiting
    this.waiting = []
    waiting.forEach((resolve) => resolve())
  }
}

/** Never splits an emoji or other character made of two UTF-16 units. */
function cutPoint(text: string, count: number): number {
  const end = Math.min(count, text.length)
  const code = text.charCodeAt(end - 1)
  return end > 0 && code >= 0xd800 && code <= 0xdbff ? Math.min(end + 1, text.length) : end
}

/** Typing is shown only when the browser says motion is welcome. */
export function prefersMotion(): boolean {
  return (
    typeof window !== 'undefined' &&
    typeof window.matchMedia === 'function' &&
    window.matchMedia('(prefers-reduced-motion: no-preference)').matches
  )
}

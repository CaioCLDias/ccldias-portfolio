import { describe, expect, it } from 'vitest'

import { Typewriter, type TypewriterOptions } from '@/chat/typewriter'

/** A clock and a frame queue the test advances by hand. */
function frames() {
  let time = 0
  let queued: (() => void) | undefined
  const options: TypewriterOptions = {
    now: () => time,
    schedule: (callback) => {
      queued = callback
      return () => {
        queued = undefined
      }
    },
  }
  const advance = (ms: number) => {
    time += ms
    const callback = queued
    queued = undefined
    callback?.()
  }
  return { options, advance, idle: () => queued === undefined }
}

function typed(options: TypewriterOptions) {
  let text = ''
  const writer = new Typewriter((piece) => {
    text += piece
  }, options)
  return { writer, text: () => text }
}

describe('Typewriter', () => {
  it('reveals text a few characters per frame', () => {
    const clock = frames()
    const { writer, text } = typed({ ...clock.options, charsPerSecond: 100, catchUpSeconds: 10 })

    writer.push('Hello world')
    expect(text()).toBe('')
    clock.advance(50)
    expect(text()).toBe('Hello')
    clock.advance(50)
    expect(text()).toBe('Hello worl')
    clock.advance(50)
    expect(text()).toBe('Hello world')
    expect(clock.idle()).toBe(true)
  })

  it('speeds up so a long backlog is shown within the catch-up time', () => {
    const clock = frames()
    const { writer, text } = typed({ ...clock.options, charsPerSecond: 10, catchUpSeconds: 1 })

    writer.push('x'.repeat(400))
    clock.advance(500)

    expect(text().length).toBe(200)
  })

  it('resolves drain once everything is shown', async () => {
    const clock = frames()
    const { writer, text } = typed({ ...clock.options, charsPerSecond: 1000 })
    let drained = false

    writer.push('Done.')
    void writer.drain().then(() => (drained = true))
    clock.advance(100)
    await Promise.resolve()

    expect(text()).toBe('Done.')
    expect(drained).toBe(true)
  })

  it('shows the rest at once on flush and drops it on cancel', async () => {
    const clock = frames()
    const flushed = typed(clock.options)
    flushed.writer.push('All of it')
    flushed.writer.flush()
    expect(flushed.text()).toBe('All of it')

    const cancelled = typed(clock.options)
    cancelled.writer.push('Never shown')
    const drained = cancelled.writer.drain()
    cancelled.writer.cancel()
    await drained
    expect(cancelled.text()).toBe('')
    expect(clock.idle()).toBe(true)
  })

  it('never splits an emoji', () => {
    const clock = frames()
    const { writer, text } = typed({ ...clock.options, charsPerSecond: 20, catchUpSeconds: 10 })

    writer.push('a😺b')
    clock.advance(100)

    expect(text()).toBe('a😺')
  })

  it('writes at once when instant', () => {
    const { writer, text } = typed({ instant: true })
    writer.push('Now')
    expect(text()).toBe('Now')
  })
})

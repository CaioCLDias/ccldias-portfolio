import { describe, expect, it } from 'vitest'

import { formatMonthYear, formatPeriod } from '@/utils/dates'
import { paragraphs } from '@/utils/text'

describe('dates', () => {
  it('formats calendar dates without shifting the day', () => {
    expect(formatMonthYear('2023-12-01', 'en')).toBe('Dec 2023')
    expect(formatMonthYear('2023-12-01', 'pt')).toMatch(/dez\.? de 2023/)
  })

  it('shows ongoing periods with the present label', () => {
    expect(formatPeriod('2021-08-01', null, 'en', 'Present')).toBe('Aug 2021 – Present')
    expect(formatPeriod('2021-08-01', '2023-01-01', 'en', 'Present')).toBe('Aug 2021 – Jan 2023')
  })
})

describe('paragraphs', () => {
  it('splits on blank lines and drops empty ones', () => {
    expect(paragraphs('One\nstill one\n\n\n  Two  \n\n')).toEqual(['One\nstill one', 'Two'])
  })
})

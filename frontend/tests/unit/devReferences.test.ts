import { describe, expect, it } from 'vitest'

import CodeAssignment from '@/components/CodeAssignment.vue'
import SectionTitle from '@/components/SectionTitle.vue'
import { compactJson, jsonTokens } from '@/utils/json'

import { mountWithPlugins } from './helpers'

describe('jsonTokens', () => {
  const body = { name: 'Caio "C" Dias', stack: ['Python', 'Vue'], projects: 10, ratio: -1.5e3, github: null, open: true }

  it('joins back into the compact JSON, which parses to the same value', () => {
    expect(jsonTokens(body).map((t) => t.text).join('')).toBe(compactJson(body))
    expect(JSON.parse(compactJson(body))).toEqual(body)
  })

  it('keeps flat arrays on one line but nested ones expanded', () => {
    const text = compactJson({ stack: ['a, b', 'c]'], rows: [{ x: [1, 2] }] })

    expect(text).toContain('"stack": ["a, b", "c]"]')
    expect(text).toContain('"x": [1, 2]')
    expect(text).toContain('"rows": [\n    {')
  })

  it('tells keys from string values, numbers and literals', () => {
    const kinds = (text: string) => jsonTokens(body).filter((t) => t.text === text).map((t) => t.kind)

    expect(kinds('"name"')).toEqual(['key'])
    expect(kinds('"Caio \\"C\\" Dias"')).toEqual(['string'])
    expect(kinds('"Python"')).toEqual(['string'])
    expect(kinds('10')).toEqual(['number'])
    expect(kinds('-1500')).toEqual(['number'])
    expect(kinds('null')).toEqual(['literal'])
    expect(kinds('true')).toEqual(['literal'])
  })
})

describe('CodeAssignment', () => {
  it('shows the value as code but gives screen readers the plain text', () => {
    const { wrapper } = mountWithPlugins(CodeAssignment, {
      props: { name: 'role', value: ['Backend', 'Tech Lead'], text: 'Backend | Tech Lead' },
    })

    expect(wrapper.get('[aria-hidden=true]').text()).toBe('role = ["Backend", "Tech Lead"]')
    expect(wrapper.get('.sr-only').text()).toBe('Backend | Tech Lead')
  })
})

describe('SectionTitle', () => {
  it('keeps the code line out of the heading', () => {
    const { wrapper } = mountWithPlugins(SectionTitle, {
      props: { code: '@featured', id: 'x' },
      slots: { default: 'Projects' },
    })

    const heading = wrapper.get('h2#x')
    expect(heading.text()).toBe('Projects')
    expect(wrapper.get('[aria-hidden=true]').text()).toBe('@featured')
  })
})

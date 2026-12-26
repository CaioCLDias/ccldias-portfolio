import { flushPromises } from '@vue/test-utils'
import { describe, expect, it, vi } from 'vitest'

import TranslationStatus from '@/admin/components/TranslationStatus.vue'
import AppHeader from '@/components/AppHeader.vue'
import AsyncContent from '@/components/AsyncContent.vue'
import TypingIndicator from '@/components/chat/TypingIndicator.vue'
import LanguageSwitcher from '@/components/LanguageSwitcher.vue'
import ProjectCard from '@/components/ProjectCard.vue'
import ProseText from '@/components/ProseText.vue'

import { mountWithPlugins, project, resume } from './helpers'

describe('LanguageSwitcher', () => {
  it('switches the language, marks it pressed and remembers it', async () => {
    const { wrapper, i18n } = mountWithPlugins(LanguageSwitcher)
    const [pt, en] = wrapper.findAll('button')

    expect(en!.attributes('aria-pressed')).toBe('true')
    await pt!.trigger('click')

    expect(i18n.global.locale.value).toBe('pt')
    expect(pt!.attributes('aria-pressed')).toBe('true')
    expect(localStorage.getItem('locale')).toBe('pt')
    expect(document.documentElement.lang).toBe('pt-BR')
  })
})

describe('ProjectCard', () => {
  it('shows only the links the project has, plus details', async () => {
    const { wrapper } = mountWithPlugins(ProjectCard, { props: { project: project() } })
    await flushPromises()

    const links = wrapper.findAll('a')
    expect(links.map((a) => a.text())).toEqual(['Website', 'Details'])
    expect(links.map((a) => a.attributes('aria-label'))).toEqual(['Website: Olla Chat', 'Details: Olla Chat'])
    expect(links[0]!.attributes('rel')).toContain('noopener')
    expect(links[1]!.attributes('href')).toBe('/projects/olla-chat')
  })

  it('lets the whole card open the details while the other links stay on top', async () => {
    const { wrapper } = mountWithPlugins(ProjectCard, { props: { project: project() } })
    await flushPromises()

    const [site, details] = wrapper.findAll('a')
    expect(details!.classes()).toContain('card-link')
    expect(site!.classes()).toEqual(expect.arrayContaining(['relative', 'z-10']))
  })

  it('shows the first five technologies and counts the rest', async () => {
    const technologies = ['Vue', 'TypeScript', 'FastAPI', 'Python', 'PostgreSQL', 'Redis', 'k3s']
    const { wrapper } = mountWithPlugins(ProjectCard, { props: { project: { ...project(), technologies } } })
    await flushPromises()

    const tags = wrapper.findAll('li').map((li) => li.text())
    expect(tags).toEqual(['Vue', 'TypeScript', 'FastAPI', 'Python', 'PostgreSQL', '+2'])
    expect(wrapper.findAll('li').at(-1)!.attributes('title')).toBe('Redis, k3s')
  })
})

describe('AppHeader', () => {
  it('links the profiles the portfolio has next to the language switch', async () => {
    const profile = { ...resume().profile, linkedin_url: 'https://www.linkedin.com/in/example' }
    const { wrapper } = mountWithPlugins(AppHeader, { props: { profile } })
    await flushPromises()

    const social = wrapper.findAll('a[target="_blank"]')
    expect(social.map((a) => a.find('img').attributes('alt'))).toEqual(['LinkedIn', 'GitHub'])
    expect(social.map((a) => a.attributes('href'))).toEqual([profile.linkedin_url, profile.github_url])
  })
})

describe('AsyncContent', () => {
  it('shows loading, then an error with retry, then the content', async () => {
    const slots = { default: '<p class="content">ready</p>' }
    const { wrapper } = mountWithPlugins(AsyncContent, { props: { loading: true, ready: false }, slots })
    expect(wrapper.get('[role=status]').text()).toBe('Loading…')

    await wrapper.setProps({ loading: false, error: new Error('x') })
    await wrapper.get('[role=alert] button').trigger('click')
    expect(wrapper.emitted('retry')).toHaveLength(1)

    await wrapper.setProps({ ready: true })
    expect(wrapper.find('.content').exists()).toBe(true)
  })
})

describe('ProseText', () => {
  it('renders text as paragraphs, never as HTML', () => {
    const { wrapper } = mountWithPlugins(ProseText, { props: { text: 'One\n\n<b>Two</b>' } })

    expect(wrapper.findAll('p').map((p) => p.text())).toEqual(['One', '<b>Two</b>'])
    expect(wrapper.find('b').exists()).toBe(false)
  })
})

describe('TranslationStatus', () => {
  const machine = {
    id: 9,
    locale: 'en' as const,
    field: 'description',
    value: 'x',
    source: 'machine' as const,
    reviewed: false,
    updated_at: null,
  }

  it('flags unreviewed machine text and asks to review it', async () => {
    const { wrapper } = mountWithPlugins(TranslationStatus, { props: { translation: machine } })

    expect(wrapper.text()).toContain('Machine translation')
    await wrapper.get('button').trigger('click')
    expect(wrapper.emitted('review')).toEqual([[9]])
  })

  it('shows nothing for human text', () => {
    const { wrapper } = mountWithPlugins(TranslationStatus, {
      props: { translation: { ...machine, source: 'human', reviewed: true } },
    })

    expect(wrapper.text()).toBe('')
  })
})

describe('TypingIndicator', () => {
  it('alternates between thinking and purring, and tells screen readers it is writing', async () => {
    vi.useFakeTimers()
    try {
      const { wrapper } = mountWithPlugins(TypingIndicator)
      const label = () => wrapper.get('[data-testid="typing-label"]').text()

      expect(label()).toBe('Thinking')
      expect(wrapper.get('.sr-only').text()).toBe('Writing')
      await vi.advanceTimersByTimeAsync(1600)
      expect(label()).toBe('Purr')
      await vi.advanceTimersByTimeAsync(1600)
      expect(label()).toBe('Thinking')
      wrapper.unmount()
    } finally {
      vi.useRealTimers()
    }
  })
})

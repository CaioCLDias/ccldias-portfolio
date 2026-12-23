import { createTestingPinia } from '@pinia/testing'
import { mount, type ComponentMountingOptions } from '@vue/test-utils'
import type { Component } from 'vue'
import { createMemoryHistory, createRouter } from 'vue-router'

import type { Project, Resume } from '@/api/types'
import { createAppI18n } from '@/i18n'

export function mountWithPlugins<C extends Component>(
  component: C,
  options: ComponentMountingOptions<C> = {},
) {
  const router = createRouter({
    history: createMemoryHistory(),
    routes: [
      { path: '/', component: { template: '<div />' } },
      { path: '/projects/:slug', name: 'project', component: { template: '<div />' } },
      { path: '/:rest(.*)*', component: { template: '<div />' } },
    ],
  })
  const i18n = createAppI18n('en')
  const wrapper = mount(component, {
    ...options,
    global: { plugins: [i18n, router, createTestingPinia({ stubActions: false })], ...options.global },
  } as ComponentMountingOptions<C>)
  return { wrapper, router, i18n }
}

export const project = (overrides: Partial<Project> = {}): Project => ({
  slug: 'olla-chat',
  name: 'Olla Chat',
  kind: 'personal',
  description: 'Chat platform',
  details: 'Long text',
  url: 'https://example.com',
  repository_url: null,
  image_url: null,
  technologies: ['Laravel'],
  featured: true,
  ...overrides,
})

export const resume = (overrides: Partial<Resume> = {}): Resume => ({
  locale: 'en',
  profile: {
    full_name: 'Caio Dias',
    headline: 'Software Engineer',
    summary: 'Hello',
    about: 'About me',
    email: 'contact@example.com',
    avatar_url: null,
    about_image_url: null,
    github_url: 'https://github.com/example',
    linkedin_url: null,
  },
  experiences: [],
  projects: [project()],
  education: [],
  certifications: [],
  skills: [],
  ...overrides,
})

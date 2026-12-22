import { flushPromises } from '@vue/test-utils'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import ImagePicker from '@/admin/components/ImagePicker.vue'
import { mediaApi } from '@/api'
import { ApiError } from '@/api/errors'
import type { MediaItem } from '@/api/types'
import ProjectCard from '@/components/ProjectCard.vue'

import { mountWithPlugins, project } from './helpers'

const item = (id: number, url = `https://cdn.example.test/images/${id}.webp`): MediaItem => ({
  id,
  url,
  width: 800,
  height: 600,
  size_bytes: 1000,
  created_at: '2026-12-22T00:00:00Z',
})

function mountPicker(value: string | null = null) {
  const updates: (string | null)[] = []
  const { wrapper } = mountWithPlugins(ImagePicker, {
    props: {
      id: 'field-image_url',
      modelValue: value,
      'onUpdate:modelValue': (next: string | null) => {
        updates.push(next)
        void wrapper.setProps({ modelValue: next })
      },
    },
  })
  return { wrapper, updates }
}

async function chooseFile(wrapper: ReturnType<typeof mountPicker>['wrapper'], file: File) {
  const input = wrapper.get('input[type=file]')
  Object.defineProperty(input.element, 'files', { value: [file], configurable: true })
  await input.trigger('change')
  await flushPromises()
}

describe('ImagePicker', () => {
  beforeEach(() => vi.restoreAllMocks())

  it('uploads a file and uses its public URL', async () => {
    const upload = vi.spyOn(mediaApi, 'upload').mockResolvedValue(item(7))
    const { wrapper, updates } = mountPicker()

    await chooseFile(wrapper, new File(['img'], 'photo.jpg', { type: 'image/jpeg' }))

    expect(upload).toHaveBeenCalledOnce()
    expect(updates).toEqual(['https://cdn.example.test/images/7.webp'])
    expect(wrapper.get('img').attributes('src')).toBe('https://cdn.example.test/images/7.webp')
  })

  it('refuses a file over 5 MB without sending it', async () => {
    const upload = vi.spyOn(mediaApi, 'upload')
    const { wrapper, updates } = mountPicker()

    await chooseFile(wrapper, new File([new Uint8Array(5 * 1024 * 1024 + 1)], 'big.jpg'))

    expect(upload).not.toHaveBeenCalled()
    expect(updates).toEqual([])
    expect(wrapper.get('[role=alert]').text()).toBe('The image is larger than 5 MB.')
  })

  it('shows the server error for an unsupported file', async () => {
    vi.spyOn(mediaApi, 'upload').mockRejectedValue(new ApiError(422, 'unsupported_image', 'x'))
    const { wrapper } = mountPicker()

    await chooseFile(wrapper, new File(['%PDF'], 'doc.pdf'))

    expect(wrapper.get('[role=alert]').text()).toBe('Only JPEG, PNG or WebP images are accepted.')
  })

  it('picks an image from the library, loading it once', async () => {
    const list = vi.spyOn(mediaApi, 'list').mockResolvedValue([item(1), item(2)])
    const { wrapper, updates } = mountPicker()

    await wrapper.get('button[aria-expanded]').trigger('click')
    await flushPromises()
    const choices = wrapper.findAll('button[aria-pressed]')
    await choices[1]!.trigger('click')
    await wrapper.get('button[aria-expanded]').trigger('click')
    await wrapper.get('button[aria-expanded]').trigger('click')
    await flushPromises()

    expect(list).toHaveBeenCalledOnce()
    expect(updates).toEqual(['https://cdn.example.test/images/2.webp'])
    expect(wrapper.findAll('button[aria-pressed=true]')).toHaveLength(1)
  })

  it('keeps an image in the library when the server says it is in use', async () => {
    vi.spyOn(mediaApi, 'list').mockResolvedValue([item(1)])
    vi.spyOn(mediaApi, 'remove').mockRejectedValue(new ApiError(409, 'media_in_use', 'x'))
    vi.spyOn(window, 'confirm').mockReturnValue(true)
    const { wrapper } = mountPicker()

    await wrapper.get('button[aria-expanded]').trigger('click')
    await flushPromises()
    await wrapper.get('button[aria-label="Delete from the library"]').trigger('click')
    await flushPromises()

    expect(wrapper.findAll('button[aria-pressed]')).toHaveLength(1)
    expect(wrapper.get('[role=alert]').text()).toContain('still used on the site')
  })

  it('treats Remove and a blank URL as no image', async () => {
    const removed = mountPicker('https://cdn.example.test/images/1.webp')
    await removed.wrapper.get('button:not([aria-expanded]):not([aria-pressed])').trigger('click')

    const blanked = mountPicker('https://cdn.example.test/images/1.webp')
    await blanked.wrapper.get('input[type=url]').setValue('  ')

    expect(removed.updates).toEqual([null])
    expect(blanked.updates).toEqual([null])
  })
})

describe('ProjectCard image', () => {
  it('shows the project image only when there is one', async () => {
    const withImage = mountWithPlugins(ProjectCard, {
      props: { project: project({ image_url: 'https://cdn.example.test/images/p.webp' }) },
    }).wrapper
    const without = mountWithPlugins(ProjectCard, { props: { project: project() } }).wrapper
    await flushPromises()

    expect(withImage.get('img').attributes()).toMatchObject({
      src: 'https://cdn.example.test/images/p.webp',
      alt: '',
      loading: 'lazy',
    })
    expect(without.find('img').exists()).toBe(false)
  })
})

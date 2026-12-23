import { expect, test } from '@playwright/test'

const sse = (...events: [string, unknown][]) =>
  events.map(([name, data]) => `event: ${name}\ndata: ${JSON.stringify(data)}\n\n`).join('')

test.beforeEach(async ({ page }) => {
  await page.addInitScript(() => localStorage.setItem('locale', 'en'))
})

test('the chat explains when the assistant is unavailable', async ({ page }) => {
  // The e2e API runs without an Anthropic key, so the real endpoint answers 503.
  await page.goto('/')
  const chat = page.getByRole('region', { name: 'Ask about Caio' })
  await expect(chat.getByText('AI-generated')).toBeVisible()

  await chat.getByRole('button', { name: 'What does Caio work on today?' }).click()

  await expect(chat.getByRole('log')).toContainText('The assistant is unavailable right now.')
  await expect(chat.getByRole('textbox', { name: 'Your question' })).toBeFocused()
})

test('the chat streams an answer and links its sources', async ({ page }) => {
  let sent: unknown
  await page.route('**/api/v1/chat?lang=en', async (route) => {
    sent = route.request().postDataJSON()
    await route.fulfill({
      status: 200,
      headers: { 'content-type': 'text/event-stream' },
      body: sse(
        ['delta', { text: 'Olla Chat is a chat platform ' }],
        ['delta', { text: 'built with Laravel [Project: Olla Chat].' }],
        [
          'done',
          {
            finish: 'answered',
            decline_reason: null,
            sources: [{ kind: 'project', label: 'Olla Chat', ref: 'olla-chat' }],
          },
        ],
      ),
    })
  })
  await page.goto('/')
  const chat = page.getByRole('region', { name: 'Ask about Caio' })

  await chat.getByRole('textbox', { name: 'Your question' }).fill('What is Olla Chat?')
  await chat.getByRole('textbox', { name: 'Your question' }).press('Enter')

  await expect(chat.getByRole('log')).toContainText(
    'Olla Chat is a chat platform built with Laravel [Project: Olla Chat].',
  )
  expect(sent).toEqual({ question: 'What is Olla Chat?', history: [], mode: 'normal' })
  await chat.getByRole('link', { name: 'Olla Chat' }).click()
  await expect(page.getByRole('heading', { level: 1, name: 'Olla Chat' })).toBeVisible()
})

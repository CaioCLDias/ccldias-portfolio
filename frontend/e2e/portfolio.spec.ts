import { expect, test } from '@playwright/test'

import { totp } from './totp'

test('public site renders from the API and switches language', async ({ page }) => {
  await page.goto('/')
  await expect(page.getByRole('heading', { level: 1, name: 'Caio Dias' })).toBeVisible()

  await page.getByRole('button', { name: 'pt', exact: true }).click()
  await expect(page.getByRole('link', { name: 'Projetos', exact: true })).toBeVisible()
  await expect(page.locator('html')).toHaveAttribute('lang', 'pt-BR')

  await page.getByRole('button', { name: 'en', exact: true }).click()
  await page.getByRole('link', { name: 'Projects', exact: true }).click()
  await expect(page).toHaveURL(/\/projects$/)
  await page.getByRole('link', { name: 'Details: Olla Chat' }).click()
  await expect(page.getByRole('heading', { level: 1, name: 'Olla Chat' })).toBeVisible()

  await page.goto('/projects/does-not-exist')
  await expect(page.getByRole('heading', { name: 'Page not found' })).toBeVisible()
})

test('admin signs in, edits a project and sees it on the public site', async ({ page }) => {
  await page.goto('/admin/projects')
  await expect(page).toHaveURL(/\/admin\/login\?redirect=/)

  await page.getByLabel('E-mail').fill(process.env.E2E_ADMIN_EMAIL!)
  await page.getByLabel('Password').fill(process.env.E2E_ADMIN_PASSWORD!)
  await page.getByLabel('Authenticator code').fill(totp(process.env.E2E_TOTP_SECRET!))
  await page.getByRole('button', { name: 'Sign in' }).click()

  await expect(page).toHaveURL(/\/admin\/projects$/)
  await page.getByRole('link', { name: 'Olla Chat', exact: true }).click()

  const english = page.locator('#text-description-en')
  await english.fill('A self-hosted chat for local LLMs.')
  await page.getByRole('button', { name: 'Save' }).click()
  await expect(page.getByText('Saved.')).toBeVisible()

  await page.goto('/projects/olla-chat')
  await page.getByRole('button', { name: 'en', exact: true }).click()
  await expect(page.getByText('A self-hosted chat for local LLMs.')).toBeVisible()
})


import { execFileSync } from 'node:child_process'
import { randomBytes } from 'node:crypto'
import { fileURLToPath } from 'node:url'

import { TEST_DATABASE_URL } from '../playwright.config'

/** Resets the *_test database, seeds it and creates an admin; credentials go to the workers' env. */
export default function globalSetup(): void {
  const password = `e2e-${randomBytes(12).toString('hex')}`
  const output = execFileSync('uv', ['run', 'python', '-m', 'scripts.e2e_fixture'], {
    cwd: fileURLToPath(new URL('../../backend', import.meta.url)),
    env: { ...process.env, DATABASE_URL: TEST_DATABASE_URL, E2E_ADMIN_PASSWORD: password },
    encoding: 'utf8',
  })
  const { email, totp_secret } = JSON.parse(output.trim().split('\n').at(-1)!) as {
    email: string
    totp_secret: string
  }
  process.env.E2E_ADMIN_EMAIL = email
  process.env.E2E_ADMIN_PASSWORD = password
  process.env.E2E_TOTP_SECRET = totp_secret
}

import { defineConfig, devices } from '@playwright/test'

/**
 * End-to-end tests run against a real backend on a disposable *_test database (see
 * e2e/global-setup.ts), behind the Vite dev server, so the session cookie and CSRF flow are real.
 */
const TEST_DATABASE_URL =
  process.env.E2E_DATABASE_URL ??
  'postgresql+psycopg://portfolio:portfolio_dev@localhost:5432/portfolio_test'
const API_PORT = 8001
const WEB_PORT = 5174

export default defineConfig({
  testDir: './e2e',
  fullyParallel: false,
  workers: 1,
  forbidOnly: !!process.env.CI,
  retries: process.env.CI ? 1 : 0,
  reporter: process.env.CI ? 'github' : 'list',
  globalSetup: './e2e/global-setup.ts',
  use: {
    baseURL: `http://localhost:${WEB_PORT}`,
    trace: 'retain-on-failure',
  },
  projects: [{ name: 'chromium', use: { ...devices['Desktop Chrome'] } }],
  webServer: [
    {
      command: `uv run uvicorn app.main:app --port ${API_PORT}`,
      cwd: '../backend',
      url: `http://localhost:${API_PORT}/api/health`,
      env: { DATABASE_URL: TEST_DATABASE_URL, ENV: 'dev', ANTHROPIC_API_KEY: '' },
      reuseExistingServer: false,
      timeout: 60_000,
    },
    {
      command: `npx vite --port ${WEB_PORT} --strictPort`,
      url: `http://localhost:${WEB_PORT}`,
      env: { VITE_API_PROXY: `http://localhost:${API_PORT}` },
      reuseExistingServer: false,
    },
  ],
})

export { TEST_DATABASE_URL }

import { defineConfig, devices } from "@playwright/test";

/**
 * E2E runs against a live stack: backend :8000 (SQLite), ml-service :8001,
 * vite dev server :5173 (see `make dev`). `npm run e2e` (Playwright) starts vite itself.
 */
export default defineConfig({
  testDir: "./e2e",
  timeout: 60_000,
  expect: { timeout: 10_000 },
  fullyParallel: false,
  workers: 1,
  use: {
    baseURL: "http://localhost:5173",
    trace: "on-first-retry",
    locale: "ru-RU",
  },
  projects: [{ name: "chromium", use: { ...devices["Desktop Chrome"] } }],
  webServer: {
    command: "npm run dev",
    url: "http://localhost:5173",
    reuseExistingServer: true,
    timeout: 30_000,
  },
});

import { defineConfig, devices } from "@playwright/test";

const PORT = 5100;
const localURL = `http://localhost:${PORT}`;

// По умолчанию e2e тесты идут против развёрнутого стенда.
// Для локального dev сервера задай E2E_BASE_URL и перезапусти playwright.
const baseURL = process.env.E2E_BASE_URL ?? "https://stud-match.mooo.com";
const useLocalServer = !process.env.E2E_BASE_URL;

export default defineConfig({
  testDir: "./tests/e2e",
  fullyParallel: true,
  forbidOnly: !!process.env.CI,
  retries: process.env.CI ? 2 : 0,
  workers: process.env.CI ? 1 : undefined,
  timeout: 120_000,
  expect: { timeout: 15_000 },
  reporter: "html",
  use: {
    baseURL,
    trace: "on-first-retry",
  },
  projects: [
    {
      name: "chromium",
      use: { ...devices["Desktop Chrome"] },
    },
  ],
  webServer: useLocalServer
    ? {
        command: "npm run dev",
        url: localURL,
        reuseExistingServer: !process.env.CI,
        timeout: 120_000,
      }
    : undefined,
});

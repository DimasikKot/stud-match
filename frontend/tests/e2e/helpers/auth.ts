import { expect, type APIResponse, type Page } from "@playwright/test";

import { BACKEND_URL } from "./env";

export async function loginViaUI(
  page: Page,
  credentials: { email: string; password: string },
) {
  await page.goto("/login");
  await page.getByPlaceholder("Почта").fill(credentials.email);
  await page.getByPlaceholder("Пароль").fill(credentials.password);
  await page.getByRole("button", { name: "Войти" }).click();
  await page.waitForURL(/\/(distributions|projects)/);
}

export async function logoutViaUI(page: Page) {
  await page.locator('button[title="Выйти"]').click();
  await page.waitForURL(/\/login/);
}

export function pageTitle(page: Page, text: string) {
  return page.locator("div.h-screen > p", { hasText: text });
}

export async function stubWindowOpen(page: Page) {
  await page.evaluate(() => {
    const w = window as unknown as { __openedUrls?: string[] };
    w.__openedUrls = [];
    window.open = ((url?: string | URL) => {
      w.__openedUrls?.push(String(url));
      return null;
    }) as typeof window.open;
  });
}

export async function openedUrls(page: Page): Promise<string[]> {
  return page.evaluate(
    () => (window as unknown as { __openedUrls?: string[] }).__openedUrls ?? [],
  );
}

export async function apiGet<T>(page: Page, path: string): Promise<T> {
  const response = await page.request.get(`${BACKEND_URL}${path}`);
  expect(response.ok(), `GET ${path} вернул ${response.status()}`).toBeTruthy();
  return (await response.json()) as T;
}

export async function apiSend(
  page: Page,
  method: "post" | "patch" | "delete",
  path: string,
  data?: unknown,
): Promise<APIResponse> {
  return page.request.fetch(`${BACKEND_URL}${path}`, { method, data });
}

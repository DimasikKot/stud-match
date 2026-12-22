import { expect, test } from "@playwright/test";

test.describe("Login page", () => {
  test("renders login form", async ({ page }) => {
    await page.goto("/login");

    await expect(page.getByPlaceholder("Почта")).toBeVisible();
    await expect(page.getByPlaceholder("Пароль")).toBeVisible();
    await expect(page.getByRole("button", { name: "Войти" })).toBeVisible();
  });

  test("redirects to login when not authenticated", async ({ page }) => {
    await page.goto("/distributions");

    await expect(page).toHaveURL(/\/login/);
  });

  test("shows error on empty submit", async ({ page }) => {
    await page.goto("/login");

    await page.getByRole("button", { name: "Войти" }).click();

    await expect(page.getByText("Введите почту и пароль")).toBeVisible();
  });
});

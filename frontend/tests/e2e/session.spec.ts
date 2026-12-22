import { expect, test } from "@playwright/test";

import { adminCredentials } from "./helpers/env";
import { loginViaUI, logoutViaUI } from "./helpers/auth";

test.describe("Сессия администратора", () => {
  test("вход, отображение сайдбара и выход", async ({ page }) => {
    await loginViaUI(page, adminCredentials());

    await expect(page).toHaveURL(/\/distributions/);
    await expect(
      page.getByRole("link", { name: "Распределения" }),
    ).toBeVisible();
    await expect(
      page.getByRole("link", { name: "Файлы студентов" }),
    ).toBeVisible();
    await expect(
      page.getByRole("link", { name: "Навыки студентов" }),
    ).toBeVisible();

    await logoutViaUI(page);

    await expect(page.getByPlaceholder("Почта")).toBeVisible();
    await page.goto("/files");
    await expect(page).toHaveURL(/\/login/);
  });
});

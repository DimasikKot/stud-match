import { expect, test } from "@playwright/test";

import { apiGet, apiSend, loginViaUI, pageTitle } from "./helpers/auth";
import { adminCredentials } from "./helpers/env";

interface SkillItem {
  id: number;
  name: string;
}

test.describe("Навыки студентов (администратор)", () => {
  // Серийно: тест добавления меняет общий счётчик навыков
  test.describe.configure({ mode: "serial" });

  test.beforeEach(async ({ page }) => {
    await loginViaUI(page, adminCredentials());
  });

  test("список навыков соответствует API", async ({ page }) => {
    await page.goto("/skills");

    const skills = await apiGet<{ data: SkillItem[] }>(page, "/skills/");

    await expect(pageTitle(page, "Навыки")).toBeVisible();
    await expect(page.getByText(`Всего: ${skills.data.length}`)).toBeVisible();

    const first = skills.data[0];
    if (first) {
      await expect(
        page.getByText(first.name, { exact: true }).first(),
      ).toBeVisible();
    }
  });

  test("добавление навыка и удаление через API", async ({ page }) => {
    // Название только из букв: цифры и дефисы бэкенд вырезает при нормализации
    const letters = "abcdefghijklmnopqrstuvwxyz";
    const suffix = Array.from(
      { length: 8 },
      () => letters[Math.floor(Math.random() * letters.length)],
    ).join("");
    const skillName = `eprov${suffix}`;
    let createdId: number | null = null;

    try {
      await page.goto("/skills");

      await page.getByPlaceholder("Название навыка").fill(skillName);
      await page.getByRole("button", { name: "Добавить" }).click();

      await expect(page.getByText("Навык добавлен")).toBeVisible();
      await expect(page.getByText(skillName, { exact: true })).toBeVisible();

      const skills = await apiGet<{ data: SkillItem[] }>(page, "/skills/");
      createdId =
        skills.data.find(
          (s) => s.name.toLowerCase() === skillName.toLowerCase(),
        )?.id ?? null;
      expect(createdId).not.toBeNull();
    } finally {
      if (createdId !== null) {
        await apiSend(page, "delete", `/skills/${createdId}`);
      }
    }
  });

  test("негативный: пустое название навыка", async ({ page }) => {
    await page.goto("/skills");

    await page.getByRole("button", { name: "Добавить" }).click();

    await expect(page.getByText("Введите название навыка")).toBeVisible();
  });
});

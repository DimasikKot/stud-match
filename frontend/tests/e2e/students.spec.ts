import { expect, test } from "@playwright/test";

import { apiGet, loginViaUI } from "./helpers/auth";
import { adminCredentials } from "./helpers/env";

interface StudentItem {
  id: number;
  fullname: string;
  has_empty_profile: boolean;
}

interface StudentFile {
  id: number;
  name: string;
  size: number;
  status: string;
  zip_id: number;
  other_student_fullnames: string[];
}

interface StudentDetail {
  id: number;
  fullname: string;
  skills_set: Record<string, unknown>;
  model_version: string;
  files: StudentFile[];
}

test.describe("Студенты (администратор)", () => {
  test.beforeEach(async ({ page }) => {
    await loginViaUI(page, adminCredentials());
  });

  test("список студентов с количеством заполненных профилей", async ({
    page,
  }) => {
    await page.goto("/students");

    const list = await apiGet<{ data: StudentItem[] }>(page, "/students/");
    const filled = list.data.filter((s) => !s.has_empty_profile).length;

    await expect(
      page.getByText(`Студенты (${filled}/${list.data.length})`),
    ).toBeVisible();

    const first = list.data[0];
    if (first) {
      await expect(
        page.locator(`p[title="${first.fullname}"]`).first(),
      ).toBeVisible();
    }
  });

  test("карточка студента: навыки и привязанные файлы", async ({ page }) => {
    await page.goto("/students");
    await page.locator("main p[title]").first().click();

    const modal = page.locator("div.fixed.inset-0");
    await expect(modal).toBeVisible();

    const idText = await modal.getByText(/ID: \d+/).textContent();
    const studentId = Number(idText?.match(/\d+/)?.[0]);
    expect(studentId).toBeGreaterThan(0);

    const detail = await apiGet<StudentDetail>(page, `/students/${studentId}`);
    await expect(modal.getByText(detail.fullname).first()).toBeVisible();

    const skillNames = Object.keys(detail.skills_set ?? {});
    if (skillNames.length === 0) {
      await expect(modal.getByText("Словарь навыков пуст")).toBeVisible();
    } else {
      await expect(modal.getByText("Словарь навыков")).toBeVisible();
      await expect(
        modal.getByText(`${skillNames[0]}:`, { exact: false }).first(),
      ).toBeVisible();
    }

    await expect(
      modal.getByText(`Привязанные файлы (${detail.files.length})`),
    ).toBeVisible();
    await expect(modal.locator('span[title*="f_id:"]')).toHaveCount(
      detail.files.length,
    );

    await modal.getByRole("button", { name: "Закрыть" }).click();
    await expect(modal).toHaveCount(0);
  });
});

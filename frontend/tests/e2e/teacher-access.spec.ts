import { expect, test, request as apiRequest } from "@playwright/test";

import { loginViaUI, pageTitle } from "./helpers/auth";
import { adminCredentials, BACKEND_URL } from "./helpers/env";

interface RegisteredUser {
  id: number;
  fullname: string;
  email: string;
  role: string;
}

const teacherEmail = `e2e.teacher.${Date.now()}@example.com`;
const teacherPassword = "E2eTeacher2026!";

let adminContext: Awaited<ReturnType<typeof apiRequest.newContext>>;
let teacher: RegisteredUser | null = null;

test.describe("Права доступа преподавателя", () => {
  test.beforeAll(async () => {
    adminContext = await apiRequest.newContext();
    const login = await adminContext.post(`${BACKEND_URL}/users/login`, {
      data: adminCredentials(),
    });
    expect(login.ok(), `login failed: ${login.status()}`).toBeTruthy();

    const register = await adminContext.post(`${BACKEND_URL}/users/register`, {
      data: {
        fullname: "E2E Преподаватель",
        email: teacherEmail,
        password: teacherPassword,
      },
    });
    expect(register.ok()).toBeTruthy();
    teacher = (await register.json()) as RegisteredUser;
    expect(teacher.role).toBe("teacher");
  });

  test.afterAll(async () => {
    if (teacher) {
      await adminContext.delete(`${BACKEND_URL}/users/${teacher.id}`);
    }
    await adminContext.dispose();
  });

  test.beforeEach(async ({ page }) => {
    await loginViaUI(page, {
      email: teacherEmail,
      password: teacherPassword,
    });
  });

  test("сайдбар не содержит админских разделов", async ({ page }) => {
    for (const label of [
      "Распределения",
      "Проекты",
      "Преподаватели",
      "Студенты",
      "Профиль",
    ]) {
      await expect(page.getByRole("link", { name: label })).toBeVisible();
    }

    for (const label of ["Файлы студентов", "Навыки студентов"]) {
      await expect(page.getByRole("link", { name: label })).toHaveCount(0);
    }
  });

  for (const path of ["/files", "/skills", "/files/zips/1"]) {
    test(`запрет доступа к ${path}`, async ({ page }) => {
      await page.goto(path);
      await page.waitForURL(/\/projects/);
      await expect(pageTitle(page, "Проекты")).toBeVisible();
    });
  }

  test("доступ к общим разделам", async ({ page }) => {
    const sections: [string, string][] = [
      ["/distributions", "Распределения"],
      ["/projects", "Проекты"],
      ["/teachers", "Преподаватели"],
      ["/students", "Студенты"],
      ["/profile", "Профиль"],
    ];

    for (const [path, title] of sections) {
      await page.goto(path);
      await expect(pageTitle(page, title)).toBeVisible();
    }
  });
});

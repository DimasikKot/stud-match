import { expect, test, type Page } from "@playwright/test";

import {
  apiGet,
  apiSend,
  loginViaUI,
  openedUrls,
  pageTitle,
  stubWindowOpen,
} from "./helpers/auth";
import { adminCredentials } from "./helpers/env";
import { buildZip } from "./helpers/zip";

interface ZipItem {
  id: number;
  name: string;
  status: string;
  date: string;
  files_count: number;
}

interface ZipFile {
  id: number;
  name: string;
  size: number;
  status: string;
  student_fullname: string | null;
  other_student_fullnames: string[];
}

interface ZipDetail extends ZipItem {
  files: ZipFile[];
}

const VIEWABLE_RE =
  /\.(pdf|txt|text|md|markdown|csv|tsv|json|xml|ya?ml|log|html?|css|jpe?g|png|gif|bmp|webp|svg|ico)$/i;

async function stableCompletedZips(page: Page): Promise<ZipDetail[]> {
  const zips = await apiGet<{ data: ZipItem[] }>(page, "/zips/");
  const candidates = zips.data
    .filter((zip) => zip.status === "completed" && zip.files_count > 0)
    .sort((a, b) => b.files_count - a.files_count)
    .slice(0, 3);
  return Promise.all(
    candidates.map((zip) => apiGet<ZipDetail>(page, `/zips/${zip.id}`)),
  );
}

async function openZipDetails(page: Page, zip: ZipDetail) {
  await page.goto("/files");
  await page.getByTitle(zip.name).click();
  await page.waitForURL(new RegExp(`/files/zips/${zip.id}`));
  await expect(page.getByText(`Архив: ${zip.name}`)).toBeVisible();
}

async function uploadZip(
  page: Page,
  archiveName: string,
  entries: { name: string; data: string }[],
): Promise<ZipItem> {
  const buffer = buildZip(entries);
  await page.locator('input[type="file"]').setInputFiles({
    name: archiveName,
    mimeType: "application/zip",
    buffer,
  });
  const [response] = await Promise.all([
    page.waitForResponse(
      (res) =>
        res.url().includes("/zips/") && res.request().method() === "POST",
    ),
    page.getByRole("button", { name: "Загрузить", exact: true }).click(),
  ]);
  expect(response.ok(), `upload failed: ${response.status()}`).toBeTruthy();
  await expect(page.getByText("Архив принят в обработку")).toBeVisible();
  const created = (await response.json()) as ZipItem[];
  return created[0];
}

async function waitZipStatus(page: Page, zipId: number): Promise<ZipDetail> {
  let detail: ZipDetail | null = null;
  await expect
    .poll(
      async () => {
        detail = await apiGet<ZipDetail>(page, `/zips/${zipId}`);
        return detail.status;
      },
      { timeout: 240_000, intervals: [3000, 5000, 10000] },
    )
    .toMatch(/completed|failed/);
  return detail as unknown as ZipDetail;
}

async function deleteArchiveFromUi(page: Page) {
  await page.getByRole("button", { name: "Удалить архив" }).click();
  await page.waitForURL(/\/files$/);
}

test.describe("Файлы студентов (администратор)", () => {
  test.beforeEach(async ({ page }) => {
    await loginViaUI(page, adminCredentials());
  });

  test("список статусов обработки и архивов", async ({ page }) => {
    await page.goto("/files");

    await expect(pageTitle(page, "Файлы студентов")).toBeVisible();
    for (const label of [
      "Не извлечено",
      "Ошибки",
      "В очереди",
      "Извлечение",
      "Пропущено",
      "Извлечено",
    ]) {
      await expect(page.getByText(label, { exact: true })).toBeVisible();
    }

    await expect(page.getByText("Загрузка файлов")).toBeVisible();
    await expect(page.getByText("Нажмите, чтобы выбрать файлы")).toBeVisible();
    await expect(page.getByText(/Загруженные архивы \(\d+\)/)).toBeVisible();

    const zips = await apiGet<{ data: ZipItem[] }>(page, "/zips/");
    const first = zips.data[0];
    if (first) {
      await expect(
        page.getByText(`Файлов: ${first.files_count}`, { exact: true }).first(),
      ).toBeVisible();
    }
  });

  test("детали архива: файлы сгруппированы по студентам", async ({ page }) => {
    const zips = await stableCompletedZips(page);
    const zip = zips[0] ?? null;
    test.skip(!zip, "Нет завершённого архива с файлами");

    await openZipDetails(page, zip as ZipDetail);

    await expect(page.getByText(`Файлов: ${zip!.files_count}`)).toBeVisible();
    await expect(page.getByText(`Файлы (${zip!.files.length})`)).toBeVisible();

    const groups = new Map<string, number>();
    for (const file of zip!.files) {
      const key = file.student_fullname ?? "Студент не привязан";
      groups.set(key, (groups.get(key) ?? 0) + 1);
    }

    for (const [studentName, count] of groups) {
      await expect(
        page.getByText(studentName, { exact: true }).first(),
      ).toBeVisible();
      await expect(
        page.getByText(`Файлов: ${count}`, { exact: true }).first(),
      ).toBeVisible();
    }

    for (const file of zip!.files.slice(0, 20)) {
      await expect(
        page.locator(`span[title*="f_id:${file.id}"]`).first(),
      ).toBeAttached();
    }
  });

  test("негативный: выбор файла не zip показывает ошибку", async ({ page }) => {
    await page.goto("/files");

    await page.locator('input[type="file"]').setInputFiles({
      name: "notes.txt",
      mimeType: "text/plain",
      buffer: Buffer.from("not an archive"),
    });

    await expect(
      page.getByText("Можно загружать только zip-архивы"),
    ).toBeVisible();
    await expect(page.getByText(/Выбрано файлов/)).toHaveCount(0);
  });

  test("загрузка zip-архива, просмотр файла и удаление архива", async ({
    page,
  }) => {
    test.setTimeout(360_000);
    await page.goto("/files");

    const stamp = Date.now();
    const archiveName = `e2e-${stamp}.zip`;
    const studentFolder = `Тестов_${stamp}`;
    const fileName = "e2e-work.txt";

    const created = await uploadZip(page, archiveName, [
      { name: `${studentFolder}/${fileName}`, data: "e2e test content" },
    ]);

    try {
      const detail = await waitZipStatus(page, created.id);
      expect(detail.status).toBe("completed");
      expect(detail.files.length).toBe(1);

      await openZipDetails(page, detail);

      const file = detail.files[0];
      const studentName = file.student_fullname ?? "Студент не привязан";
      await expect(page.getByText(studentName, { exact: true })).toBeVisible();
      await expect(
        page.locator(`span[title*="f_id:${file.id}"]`).first(),
      ).toBeAttached();

      await stubWindowOpen(page);
      await page.locator(`span[title*="f_id:${file.id}"]`).first().click();
      expect((await openedUrls(page)).join(" ")).toContain(
        `/files/${file.id}/view`,
      );

      await page
        .getByTitle(/\d+(\.\d+)?\s?(Б|КБ|МБ)/)
        .first()
        .click();
      expect((await openedUrls(page)).join(" ")).toContain(
        `/files/${file.id}/download`,
      );

      await deleteArchiveFromUi(page);

      await expect
        .poll(async () => {
          const zips = await apiGet<{ data: ZipItem[] }>(page, "/zips/");
          return zips.data.some((zip) => zip.id === created.id);
        })
        .toBe(false);
    } finally {
      await apiSend(page, "delete", `/zips/${created.id}`);
    }
  });

  test("просмотр файла в браузере открывает inline-страницу", async ({
    page,
  }) => {
    const zips = await stableCompletedZips(page);
    let zip: ZipDetail | null = null;
    let viewable: ZipFile | null = null;
    for (const candidate of zips) {
      const found = candidate.files.find((file) => VIEWABLE_RE.test(file.name));
      if (found) {
        zip = candidate;
        viewable = found;
        break;
      }
    }
    test.skip(
      !zip || !viewable,
      "В архивах нет файлов, доступных для просмотра",
    );

    await page.goto(`/files/zips/${zip!.id}`);
    await expect(page.getByText(`Архив: ${zip!.name}`)).toBeVisible();

    await stubWindowOpen(page);
    await page.locator(`span[title*="f_id:${viewable!.id}"]`).first().click();
    expect((await openedUrls(page)).join(" ")).toContain(
      `/files/${viewable!.id}/view`,
    );
  });

  test("удаление файла через UI удаляет его на сервере", async ({ page }) => {
    test.setTimeout(360_000);
    await page.goto("/files");

    const stamp = Date.now();
    const created = await uploadZip(page, `e2e-del-${stamp}.zip`, [
      {
        name: `Тестов_${stamp}/e2e-delete.txt`,
        data: "file to delete",
      },
    ]);
    const detail = await waitZipStatus(page, created.id);
    expect(detail.status).toBe("completed");
    expect(detail.files.length).toBe(1);

    const file = detail.files[0];

    try {
      await openZipDetails(page, detail);

      await page.getByTitle("Удалить файл").first().click();
      await expect(page.getByText("Файл удалён")).toBeVisible();

      await page.reload();
      await expect(page.getByText(`Архив: ${detail.name}`)).toBeVisible();

      await expect(page.locator(`span[title*="f_id:${file.id}"]`)).toHaveCount(
        0,
      );
    } finally {
      await page.goto(`/files/zips/${created.id}`);
      const deleteButton = page.getByRole("button", {
        name: "Удалить архив",
      });
      if (await deleteButton.isVisible().catch(() => false)) {
        await deleteButton.click();
        await page.waitForURL(/\/files$/);
      }
      await apiSend(page, "delete", `/zips/${created.id}`);
    }
  });
});

import { describe, expect, test } from "vitest";

import { isViewableFile } from "@/shared/utils/isViewableFile";

describe("isViewableFile", () => {
  test("pdf files are viewable", () => {
    expect(isViewableFile("report.pdf")).toBe(true);
    expect(isViewableFile("REPORT.PDF")).toBe(true);
  });

  test("image files are viewable", () => {
    expect(isViewableFile("photo.jpg")).toBe(true);
    expect(isViewableFile("image.JPEG")).toBe(true);
    expect(isViewableFile("pic.png")).toBe(true);
    expect(isViewableFile("anim.gif")).toBe(true);
    expect(isViewableFile("img.webp")).toBe(true);
    expect(isViewableFile("icon.svg")).toBe(true);
  });

  test("text files are viewable", () => {
    expect(isViewableFile("notes.txt")).toBe(true);
    expect(isViewableFile("readme.md")).toBe(true);
    expect(isViewableFile("data.csv")).toBe(true);
    expect(isViewableFile("config.json")).toBe(true);
    expect(isViewableFile("page.html")).toBe(true);
  });

  test("binary and office files are not viewable", () => {
    expect(isViewableFile("archive.zip")).toBe(false);
    expect(isViewableFile("doc.docx")).toBe(false);
    expect(isViewableFile("sheet.xlsx")).toBe(false);
    expect(isViewableFile("slides.pptx")).toBe(false);
    expect(isViewableFile("program.exe")).toBe(false);
  });

  test("files without extension are not viewable", () => {
    expect(isViewableFile("README")).toBe(false);
    expect(isViewableFile("archive.tar.gz")).toBe(false);
  });
});

import { describe, expect, test } from "vitest";

import { formatSize } from "@/shared/utils/size";

describe("formatSize", () => {
  test("bytes less than 1024", () => {
    expect(formatSize(0)).toBe("0 Б");
    expect(formatSize(500)).toBe("500 Б");
    expect(formatSize(1023)).toBe("1023 Б");
  });

  test("kilobytes", () => {
    expect(formatSize(1024)).toBe("1.0 КБ");
    expect(formatSize(1536)).toBe("1.5 КБ");
    expect(formatSize(1024 * 1024 - 1)).toBe("1024.0 КБ");
  });

  test("megabytes", () => {
    expect(formatSize(1024 * 1024)).toBe("1.0 МБ");
    expect(formatSize(5 * 1024 * 1024)).toBe("5.0 МБ");
  });
});

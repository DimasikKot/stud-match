import { describe, expect, test } from "vitest";

import { getComponentsAltClickPath } from "@/shared/constants/sidebar";

describe("getComponentsAltClickPath", () => {
  test("returns components path for admin alt click", () => {
    expect(getComponentsAltClickPath(true, true)).toBe("/components");
  });

  test("returns null for regular click or non admin", () => {
    expect(getComponentsAltClickPath(true, false)).toBeNull();
    expect(getComponentsAltClickPath(false, true)).toBeNull();
    expect(getComponentsAltClickPath(false, false)).toBeNull();
  });
});

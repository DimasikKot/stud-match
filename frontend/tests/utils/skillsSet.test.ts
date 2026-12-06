import { describe, expect, test } from "vitest";

import { skillsSetToLevels, skillsSetToNames } from "@/shared/utils/skillsSet";

describe("skillsSetToNames", () => {
  test("returns keys of skills set", () => {
    expect(skillsSetToNames({ python: 0.9, sql: 0.5 })).toEqual([
      "python",
      "sql",
    ]);
  });

  test("empty and nullish input", () => {
    expect(skillsSetToNames({})).toEqual([]);
    expect(skillsSetToNames(null)).toEqual([]);
    expect(skillsSetToNames(undefined)).toEqual([]);
  });
});

describe("skillsSetToLevels", () => {
  test("keeps numeric levels", () => {
    expect(skillsSetToLevels({ python: 0.9, sql: 1 })).toEqual({
      python: 0.9,
      sql: 1,
    });
  });

  test("non numeric level defaults to 1", () => {
    expect(
      skillsSetToLevels({ python: "high", sql: null, rust: true }),
    ).toEqual({ python: 1, sql: 1, rust: 1 });
  });

  test("empty and nullish input", () => {
    expect(skillsSetToLevels({})).toEqual({});
    expect(skillsSetToLevels(null)).toEqual({});
    expect(skillsSetToLevels(undefined)).toEqual({});
  });
});

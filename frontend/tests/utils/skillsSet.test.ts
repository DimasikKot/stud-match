import { describe, expect, test } from "vitest";

import {
  formatSkillValue,
  projectSkillColumns,
  skillsSetToLevels,
  skillsSetToNames,
  truncateSkillName,
  truncateText,
} from "@/shared/utils/skillsSet";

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

describe("projectSkillColumns", () => {
  test("collects project and student skills", () => {
    expect(
      projectSkillColumns({
        skills: { python: 0.6, sql: 0.4 },
        students: [{ skills: { sql: 0.5, docker: 0.7 } }],
        variants: [{ students: [{ skills: { git: 0.8 } }] }],
      }),
    ).toEqual(["sql", "docker", "git", "python"]);
  });

  test("collects skills only from variants", () => {
    expect(
      projectSkillColumns({
        variants: [
          {
            students: [
              { skills: { django: 0.8 } },
              { skills: { python: 0.6 } },
            ],
          },
        ],
      }),
    ).toEqual(["django", "python"]);
  });

  test("sorts skills by student count", () => {
    expect(
      projectSkillColumns({
        skills: { python: 0.6, django: 0.4, analysis: 0.4 },
        variants: [
          {
            students: [
              {
                student_id: 1,
                skills: { python: 0.3, django: 0.5, analysis: 0.2 },
              },
              { student_id: 2, skills: { python: 0.3, django: 0.5 } },
              { student_id: 3, skills: { python: 0.3 } },
            ],
          },
        ],
      }),
    ).toEqual(["python", "django", "analysis"]);
  });

  test("returns empty list without skills", () => {
    expect(projectSkillColumns({})).toEqual([]);
  });
});

describe("formatSkillValue", () => {
  test("formats skill level", () => {
    expect(formatSkillValue(0.6)).toBe("0.6");
    expect(formatSkillValue(0.65)).toBe("0.65");
    expect(formatSkillValue(0.333)).toBe("0.333");
    expect(formatSkillValue(0.3333)).toBe("0.3333");
    expect(formatSkillValue(1)).toBe("1");
    expect(formatSkillValue(0)).toBe("0");
  });
});

describe("truncateSkillName", () => {
  test("truncates long skill names", () => {
    expect(truncateSkillName("python programming")).toBe("python pro…");
    expect(truncateSkillName("python")).toBe("python");
  });
});

describe("truncateText", () => {
  test("truncates long text", () => {
    expect(truncateText("Печки Антон Владимирович", 20)).toBe(
      "Печки Антон Владимир…",
    );
    expect(truncateText("Печки Антон", 20)).toBe("Печки Антон");
  });
});

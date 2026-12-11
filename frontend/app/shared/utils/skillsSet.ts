export const skillsSetToNames = (
  skillsSet?: Record<string, unknown> | null,
): string[] => Object.keys(skillsSet ?? {});

export const skillsSetToLevels = (
  skillsSet?: Record<string, unknown> | null,
): Record<string, number> =>
  Object.fromEntries(
    Object.entries(skillsSet ?? {}).map(([name, level]) => [
      name,
      typeof level === "number" ? level : 1,
    ]),
  );

type SkillOwner = {
  skills?: Record<string, number>;
};

type SkillProject = {
  skills?: Record<string, number>;
  students?: SkillOwner[];
  variants?: Array<{ students?: SkillOwner[] }>;
};

export const projectSkillColumns = (project: SkillProject): string[] => {
  const columns: string[] = [];
  const addColumn = (skill: string) => {
    if (!columns.includes(skill)) columns.push(skill);
  };

  Object.keys(project.skills ?? {}).forEach(addColumn);
  (project.students ?? []).forEach((student) =>
    Object.keys(student.skills ?? {}).forEach(addColumn),
  );
  (project.variants ?? []).forEach((variant) =>
    (variant.students ?? []).forEach((student) =>
      Object.keys(student.skills ?? {}).forEach(addColumn),
    ),
  );

  return columns;
};

export const formatSkillValue = (value: number): string =>
  String(Number(value.toFixed(4)));

export const truncateText = (text: string, maxLength = 10): string =>
  text.length > maxLength ? `${text.slice(0, maxLength)}…` : text;

export const truncateSkillName = (name: string, maxLength = 10): string =>
  truncateText(name, maxLength);

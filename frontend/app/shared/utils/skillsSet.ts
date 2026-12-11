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
  student_id?: number;
  id?: number;
  name?: string;
  fullname?: string;
};

type SkillProject = {
  skills?: Record<string, number>;
  students?: SkillOwner[];
  variants?: Array<{ students?: SkillOwner[] }>;
};

export const projectSkillColumns = (project: SkillProject): string[] => {
  const columns: string[] = [];
  const skillStudents = new Map<string, Set<string>>();
  const addColumn = (skill: string) => {
    if (!skillStudents.has(skill)) {
      skillStudents.set(skill, new Set());
      columns.push(skill);
    }
  };

  Object.keys(project.skills ?? {}).forEach(addColumn);

  const students = [
    ...(project.students ?? []),
    ...(project.variants ?? []).flatMap((variant) => variant.students ?? []),
  ];
  let fallbackIndex = 0;
  students.forEach((student) => {
    const studentKey = String(
      student.student_id ??
        student.id ??
        student.fullname ??
        student.name ??
        `student:${fallbackIndex}`,
    );
    fallbackIndex += 1;
    Object.keys(student.skills ?? {}).forEach((skill) => {
      addColumn(skill);
      skillStudents.get(skill)?.add(studentKey);
    });
  });

  const order = new Map(columns.map((skill, index) => [skill, index]));
  return [...columns].sort(
    (a, b) =>
      (skillStudents.get(b)?.size ?? 0) - (skillStudents.get(a)?.size ?? 0) ||
      (order.get(a) ?? 0) - (order.get(b) ?? 0),
  );
};

export const formatSkillValue = (value: number): string =>
  String(Number(value.toFixed(4)));

export const truncateText = (text: string, maxLength = 10): string =>
  text.length > maxLength ? `${text.slice(0, maxLength)}…` : text;

export const truncateSkillName = (name: string, maxLength = 10): string =>
  truncateText(name, maxLength);

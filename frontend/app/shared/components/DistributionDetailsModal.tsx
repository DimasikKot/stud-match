import { useMemo } from "react";

import type {
  DistributionResponse,
  DistributionStatusValue,
} from "@/shared/api/distributions";
import { ButtonUI } from "@/shared/components/UI/ButtonUI";
import { IconUI } from "@/shared/components/UI/IconUI";
import { TextUI } from "@/shared/components/UI/TextUI";
import {
  formatSkillValue,
  projectSkillColumns,
  truncateText,
} from "@/shared/utils/skillsSet";

const STATUS_LABELS: Record<DistributionStatusValue, string> = {
  not_started: "Не начато",
  queued: "В очереди",
  distributing: "Распределяется",
  distributed: "Распределено",
  failed: "Ошибка",
};

const STATUS_CLASSES: Record<DistributionStatusValue, string> = {
  not_started: "text-gray-600",
  queued: "text-blue-700",
  distributing: "text-amber-600",
  distributed: "text-green-700",
  failed: "text-red-600",
};

type ResultStudent = {
  student_id?: number;
  id?: number;
  name?: string;
  fullname?: string;
  skills?: Record<string, number>;
};

type ResultVariant = {
  students?: ResultStudent[];
  size?: number;
  error?: number;
};

type ResultProject = {
  project_id?: number;
  id?: number;
  name?: string;
  project_name?: string;
  teacher_id?: number | null;
  teacher_name?: string | null;
  students?: ResultStudent[];
  variants?: ResultVariant[];
  skills?: Record<string, number>;
  error?: number;
};

type ResultTeacherGroup = {
  key: string;
  name: string;
  projects: ResultProject[];
};

type NormalizedResult = {
  teachers: ResultTeacherGroup[];
  unassignedStudents: ResultStudent[];
  studentsTotal: number | null;
  studentsAssigned: number | null;
  maxError: number | null;
};

function studentLabel(student: ResultStudent): string {
  return (
    student.fullname ??
    student.name ??
    `ID ${student.student_id ?? student.id ?? "?"}`
  );
}

function projectLabel(project: ResultProject): string {
  return (
    project.name ??
    project.project_name ??
    `Проект #${project.project_id ?? project.id ?? "?"}`
  );
}

function teacherKey(project: ResultProject, index: number): string {
  if (project.teacher_name) return `name:${project.teacher_name}`;
  if (project.teacher_id != null) return `id:${project.teacher_id}`;
  return `none:${index}`;
}

function teacherLabel(project: ResultProject): string {
  if (project.teacher_name) return project.teacher_name;
  if (project.teacher_id != null) return `Преподаватель #${project.teacher_id}`;
  return "Без преподавателя";
}

function groupProjects(projects: ResultProject[]): ResultTeacherGroup[] {
  const groups = new Map<string, ResultTeacherGroup>();
  projects.forEach((project, index) => {
    const key = teacherKey(project, index);
    const existing = groups.get(key);
    if (existing) {
      existing.projects.push(project);
    } else {
      groups.set(key, {
        key,
        name: teacherLabel(project),
        projects: [project],
      });
    }
  });
  return [...groups.values()];
}

function normalizeResult(
  result: DistributionResponse["result_set"],
): NormalizedResult {
  const empty: NormalizedResult = {
    teachers: [],
    unassignedStudents: [],
    studentsTotal: null,
    studentsAssigned: null,
    maxError: null,
  };

  if (!result || (typeof result !== "object" && !Array.isArray(result))) {
    return empty;
  }

  if (Array.isArray(result)) {
    const items = result as Array<Record<string, unknown>>;
    const hasNestedProjects = items.some((item) =>
      Array.isArray(item.projects),
    );

    if (hasNestedProjects) {
      return {
        ...empty,
        teachers: items
          .filter((item) => Array.isArray(item.projects))
          .map((item, index) => ({
            key: `teacher:${item.teacher_id ?? item.id ?? index}`,
            name:
              (item.teacher_name as string | undefined) ??
              (item.name as string | undefined) ??
              `Преподаватель #${item.teacher_id ?? item.id ?? index}`,
            projects: (item.projects as ResultProject[]) ?? [],
          })),
      };
    }

    return { ...empty, teachers: groupProjects(items as ResultProject[]) };
  }

  const record = result as Record<string, unknown>;
  const projects = Array.isArray(record.projects)
    ? (record.projects as ResultProject[])
    : [];

  const teachers = Array.isArray(record.teachers)
    ? (record.teachers as Array<Record<string, unknown>>)
    : [];

  const teacherGroups: ResultTeacherGroup[] = teachers.length
    ? teachers.map((teacher, index) => ({
        key: `teacher:${teacher.teacher_id ?? teacher.id ?? index}`,
        name:
          (teacher.teacher_name as string | undefined) ??
          (teacher.name as string | undefined) ??
          `Преподаватель #${teacher.teacher_id ?? teacher.id ?? index}`,
        projects: Array.isArray(teacher.projects)
          ? (teacher.projects as ResultProject[])
          : [],
      }))
    : groupProjects(projects);

  return {
    ...empty,
    teachers: teacherGroups,
    unassignedStudents: Array.isArray(record.unassigned_students)
      ? (record.unassigned_students as ResultStudent[])
      : [],
    studentsTotal:
      typeof record.students_total === "number" ? record.students_total : null,
    studentsAssigned:
      typeof record.students_assigned === "number"
        ? record.students_assigned
        : null,
    maxError: typeof record.max_error === "number" ? record.max_error : null,
  };
}

function StudentName({ student }: { student: ResultStudent }) {
  const label = studentLabel(student);

  return (
    <TextUI variant="desc" span title={label} isSelectable>
      {truncateText(label, 34)}
    </TextUI>
  );
}

function VariantStudentsGrid({
  students,
  skillColumns,
}: {
  students: ResultStudent[];
  skillColumns: string[];
}) {
  const perStudentSkills = students.map((student) =>
    skillColumns.flatMap((skill) => {
      const value = student.skills?.[skill];
      return typeof value === "number" ? [{ skill, value }] : [];
    }),
  );
  const maxSkillCount = Math.max(
    0,
    ...perStudentSkills.map((items) => items.length),
  );

  return (
    <div
      className="grid grid-flow-col auto-cols-max gap-x-1 gap-y-1 overflow-x-auto pb-1"
      style={{ gridTemplateRows: `repeat(${students.length}, auto)` }}
    >
      {students.map((student, studentIndex) => {
        const studentKey = student.student_id ?? student.id ?? studentIndex;
        return (
          <div key={studentKey} className="w-64">
            <StudentName student={student} />
          </div>
        );
      })}
      {Array.from({ length: maxSkillCount * students.length }, (_, index) => {
        const slot = Math.floor(index / students.length);
        const studentIndex = index % students.length;
        const item = perStudentSkills[studentIndex][slot];

        if (!item) {
          return null;
        }

        return (
          <span
            key={`skill-${slot}-${studentIndex}`}
            title={`${item.skill}: ${formatSkillValue(item.value)}`}
            className="truncate border border-gray-200 bg-gray-100 px-1 py-0.5 text-xs text-gray-700 w-fit select-none"
          >
            {item.skill}: {formatSkillValue(item.value)}
          </span>
        );
      })}
    </div>
  );
}

function VariantSkillsChips({
  heading,
  requiredSkills,
  coveredSkills,
}: {
  heading: string;
  requiredSkills: Array<{ skill: string; value: number }>;
  coveredSkills: Set<string>;
}) {
  return (
    <div className="flex flex-wrap items-center gap-1 border-b border-gray-200 px-3 py-1.5">
      <TextUI variant="label" span isSelectable>
        {heading}
      </TextUI>

      {requiredSkills.map(({ skill, value }) => (
        <span
          key={skill}
          title={`${skill}: ${formatSkillValue(value)}`}
          className={
            coveredSkills.has(skill)
              ? "border border-gray-200 bg-gray-100 px-1 py-0.5 text-xs text-gray-700"
              : "border border-red-200 bg-red-50 px-1 py-0.5 text-xs text-red-900"
          }
        >
          {skill}: {formatSkillValue(value)}
        </span>
      ))}
    </div>
  );
}

function ProjectResultCard({ project }: { project: ResultProject }) {
  const skillColumns = projectSkillColumns(project);
  const variants = project.variants ?? [];
  const requiredSkills = skillColumns.flatMap((skill) => {
    const value = project.skills?.[skill];
    return typeof value === "number" ? [{ skill, value }] : [];
  });

  return (
    <div className="border border-gray-300">
      <div className="sticky top-4.5 z-20 flex flex-wrap items-baseline justify-between gap-x-4 gap-y-1 border -m-px border-gray-300 bg-gray-50 px-3 py-2">
        <TextUI variant="normal" isSelectable>
          {projectLabel(project)}
        </TextUI>
      </div>

      {variants.length > 0 ? (
        <div className="overflow-x-auto p-2">
          <div className="flex min-w-full flex-col gap-2">
            {variants.map((variant, variantIndex) => {
              const students = variant.students ?? [];
              const coveredSkills = new Set(
                students.flatMap((student) =>
                  Object.keys(student.skills ?? {}),
                ),
              );
              const coveredCount = requiredSkills.filter(({ skill }) =>
                coveredSkills.has(skill),
              ).length;

              return (
                <div
                  key={`variant-${variantIndex}`}
                  className="border border-gray-200"
                >
                  <VariantSkillsChips
                    heading={`Вариант ${variantIndex + 1} - Ошибка: ${formatSkillValue(variant.error ?? 0)} - Навыки ${coveredCount}/${requiredSkills.length}:`}
                    requiredSkills={requiredSkills}
                    coveredSkills={coveredSkills}
                  />

                  <div className="px-3 py-2">
                    {students.length > 0 ? (
                      <VariantStudentsGrid
                        students={students}
                        skillColumns={skillColumns}
                      />
                    ) : (
                      <TextUI variant="desc" isSelectable>
                        Студенты не назначены
                      </TextUI>
                    )}
                  </div>
                </div>
              );
            })}
          </div>
        </div>
      ) : (
        <div className="px-3 py-2">
          <TextUI variant="desc">Варианты не подобраны</TextUI>
        </div>
      )}
    </div>
  );
}

export const DistributionDetailsModal = ({
  distribution,
  isLoading,
  hasError,
  onClose,
}: {
  distribution: DistributionResponse | null;
  isLoading: boolean;
  hasError: boolean;
  onClose: () => void;
}) => {
  const result = useMemo(
    () =>
      distribution
        ? normalizeResult(distribution.result_set)
        : {
            teachers: [],
            unassignedStudents: [],
            studentsTotal: null,
            studentsAssigned: null,
            maxError: null,
          },
    [distribution],
  );

  const hasResult =
    result.teachers.length > 0 ||
    result.unassignedStudents.length > 0 ||
    result.studentsTotal !== null;

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 p-4"
      onClick={onClose}
    >
      <div
        className="bg-white border border-gray-300 w-full max-w-6xl max-h-[85vh]
          flex flex-col overflow-hidden"
        onClick={(event) => event.stopPropagation()}
      >
        <div className="flex items-start justify-between gap-4 px-6 py-4 border-b border-gray-300">
          <div className="min-w-0">
            <TextUI variant="title" className="line-clamp-1">
              {distribution ? distribution.name : "Распределение"}
            </TextUI>
            {distribution && (
              <div className="flex flex-wrap items-center gap-x-3 gap-y-1 mt-1">
                <TextUI
                  variant="label"
                  className={STATUS_CLASSES[distribution.status]}
                  isSelectable
                >
                  {STATUS_LABELS[distribution.status]}
                </TextUI>

                <TextUI variant="desc" isSelectable>
                  Версия модели: {distribution.model_version}
                </TextUI>

                <TextUI variant="desc" isSelectable>
                  Обновлено:{" "}
                  {new Date(distribution.updated_at).toLocaleString("ru-RU")}
                </TextUI>
              </div>
            )}
          </div>

          <ButtonUI variant="icon" onClick={onClose} title="Закрыть">
            <IconUI size="24px" name="close" />
          </ButtonUI>
        </div>

        <div className="flex-1 overflow-y-auto px-6 py-4 flex flex-col gap-6">
          {isLoading ? (
            <TextUI variant="desc">Загрузка...</TextUI>
          ) : hasError ? (
            <TextUI variant="error" isSelectable>
              Не удалось загрузить результат распределения
            </TextUI>
          ) : !distribution ? null : !hasResult ? (
            <TextUI variant="desc" isSelectable>
              Результат распределения пока отсутствует
            </TextUI>
          ) : (
            <>
              <div className="flex flex-wrap gap-x-6 gap-y-1">
                {result.studentsTotal !== null && (
                  <TextUI variant="desc" isSelectable>
                    Студентов всего: {result.studentsTotal}
                  </TextUI>
                )}

                {result.studentsAssigned !== null && (
                  <TextUI variant="desc" isSelectable>
                    Распределено: {result.studentsAssigned}
                  </TextUI>
                )}

                {result.maxError !== null && (
                  <TextUI variant="desc" isSelectable>
                    Максимальная ошибка: {result.maxError}
                  </TextUI>
                )}

                <TextUI variant="desc" isSelectable>
                  Проектов в результате:{" "}
                  {result.teachers.reduce(
                    (sum, teacher) => sum + teacher.projects.length,
                    0,
                  )}
                </TextUI>
              </div>

              {result.teachers.map((teacher) => (
                <div key={teacher.key}>
                  <div className="sticky -top-4.5 z-30 flex h-10 items-center border -mx-4 px-4 -my-1 border-gray-300 bg-gray-50 ">
                    <TextUI
                      variant="subtitle"
                      className="truncate"
                      isSelectable
                      title={teacher.name}
                    >
                      {teacher.name}
                    </TextUI>
                  </div>

                  <div className="flex flex-col gap-2">
                    {teacher.projects.map((project, index) => (
                      <ProjectResultCard
                        key={project.project_id ?? project.id ?? index}
                        project={project}
                      />
                    ))}
                  </div>
                </div>
              ))}

              {result.unassignedStudents.length > 0 && (
                <div>
                  <TextUI variant="header" className="mb-2" isSelectable>
                    Нераспределённые студенты (
                    {result.unassignedStudents.length})
                  </TextUI>
                  <ul className="list-disc list-inside">
                    {result.unassignedStudents.map((student, index) => (
                      <li key={index}>
                        <StudentName student={student} />
                      </li>
                    ))}
                  </ul>
                </div>
              )}
            </>
          )}
        </div>
      </div>
    </div>
  );
};

import { Fragment, useMemo } from "react";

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
  truncateSkillName,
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

type ResultTeacher = {
  teacher_id?: number;
  id?: number;
  name?: string;
  fullname?: string;
};

type ResultProject = {
  project_id?: number;
  id?: number;
  name?: string;
  project_name?: string;
  teacher_id?: number | null;
  teacher_name?: string | null;
  teachers?: ResultTeacher[];
  students?: ResultStudent[];
  variants?: ResultVariant[];
  skills?: Record<string, number>;
  coverage?: Record<string, number>;
  error?: number;
  sum_d?: number | null;
  weighted_sum?: number | null;
};

type ResultTeacherGroup = {
  key: string;
  name: string;
  projects: ResultProject[];
};

type NormalizedResult = {
  teachers: ResultTeacherGroup[];
  flatProjects: ResultProject[] | null;
  unassignedStudents: ResultStudent[];
  unassignedTeachers: ResultTeacher[];
  studentsTotal: number | null;
  studentsAssigned: number | null;
  teachersTotal: number | null;
  teachersAssigned: number | null;
  maxError: number | null;
  maxErrorNoisy: number | null;
  caseNumber: number | null;
  solver: string | null;
  warnings: string[];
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

function teacherEntityLabel(teacher: ResultTeacher): string {
  return (
    teacher.fullname ??
    teacher.name ??
    `Преподаватель #${teacher.teacher_id ?? teacher.id ?? "?"}`
  );
}

function normalizeResult(
  result: DistributionResponse["result_set"],
): NormalizedResult {
  const empty: NormalizedResult = {
    teachers: [],
    flatProjects: null,
    unassignedStudents: [],
    unassignedTeachers: [],
    studentsTotal: null,
    studentsAssigned: null,
    teachersTotal: null,
    teachersAssigned: null,
    maxError: null,
    maxErrorNoisy: null,
    caseNumber: null,
    solver: null,
    warnings: [],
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

  const isNewFormat = typeof record.case === "number";
  if (isNewFormat) {
    return {
      ...empty,
      flatProjects: projects,
      unassignedStudents: Array.isArray(record.unassigned_students)
        ? (record.unassigned_students as ResultStudent[])
        : [],
      unassignedTeachers: Array.isArray(record.unassigned_teachers)
        ? (record.unassigned_teachers as ResultTeacher[])
        : [],
      studentsTotal:
        typeof record.students_total === "number"
          ? record.students_total
          : null,
      studentsAssigned:
        typeof record.students_assigned === "number"
          ? record.students_assigned
          : null,
      teachersTotal:
        typeof record.teachers_total === "number"
          ? record.teachers_total
          : null,
      teachersAssigned:
        typeof record.teachers_assigned === "number"
          ? record.teachers_assigned
          : null,
      maxError: typeof record.max_error === "number" ? record.max_error : null,
      maxErrorNoisy:
        typeof record.max_error_noisy === "number"
          ? record.max_error_noisy
          : null,
      caseNumber: typeof record.case === "number" ? record.case : null,
      solver: typeof record.solver === "string" ? record.solver : null,
      warnings: Array.isArray(record.warnings)
        ? (record.warnings as string[])
        : [],
    };
  }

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

const CASE_LABELS: Record<number, string> = {
  1: "один проект",
  2: "минимакс",
  3: "с обязательным покрытием",
};

const SOLVER_LABELS: Record<string, string> = {
  exact: "точный перебор",
  heuristic: "эвристика",
};

function StudentName({ student }: { student: ResultStudent }) {
  const label = studentLabel(student);

  return (
    <TextUI variant="desc" span title={label}>
      {truncateText(label, 24)}
    </TextUI>
  );
}

function ProjectResultTable({ project }: { project: ResultProject }) {
  const skillColumns = projectSkillColumns(project);
  const variants = project.variants ?? [];
  const coverageEntries = Object.entries(project.coverage ?? {});

  return (
    <div className="border border-gray-300">
      <div className="flex flex-wrap items-baseline justify-between gap-x-4 gap-y-1 border-b border-gray-300 bg-gray-50 px-3 py-2">
        <TextUI variant="normal">{projectLabel(project)}</TextUI>
        <TextUI variant="desc">
          Вариантов: {variants.length} · Навыков: {skillColumns.length}
          {typeof project.error === "number" && ` · Ошибка: ${project.error}`}
        </TextUI>
      </div>

      {variants.length > 0 ? (
        <div className="overflow-x-auto">
          <table className="w-full min-w-160 border-collapse text-sm">
            <thead>
              <tr className="border-b border-gray-300 bg-white text-left">
                <th className="min-w-56 border-r border-gray-300 px-3 py-2 align-top last:border-r-0">
                  <TextUI variant="label" span>
                    Состав
                  </TextUI>
                </th>
                {skillColumns.map((skill) => {
                  const target = project.skills?.[skill];
                  return (
                    <th
                      key={skill}
                      className="min-w-36 border-r border-gray-300 px-3 py-2 align-top last:border-r-0"
                    >
                      <TextUI
                        variant="label"
                        span
                        title={
                          typeof target === "number"
                            ? `${skill}: ${formatSkillValue(target)}`
                            : skill
                        }
                      >
                        {truncateSkillName(skill)}
                        {typeof target === "number" &&
                          `: ${formatSkillValue(target)}`}
                      </TextUI>
                    </th>
                  );
                })}
              </tr>
            </thead>
            <tbody>
              {variants.map((variant, variantIndex) => {
                const students = variant.students ?? [];

                return (
                  <Fragment key={`variant-${variantIndex}`}>
                    <tr className="border-b border-gray-200 bg-gray-50/60">
                      <td className="border-r border-gray-300 px-3 py-1.5 last:border-r-0">
                        <TextUI variant="label" span>
                          Вариант {variantIndex + 1} Ошибка:{" "}
                          {formatSkillValue(variant.error ?? 0)}
                        </TextUI>
                      </td>
                      {skillColumns.map((skill) => (
                        <td
                          key={skill}
                          className="border-r border-gray-300 px-3 py-1.5 last:border-r-0"
                        />
                      ))}
                    </tr>

                    {students.length > 0 ? (
                      students.map((student, studentIndex) => {
                        const studentKey =
                          student.student_id ?? student.id ?? studentIndex;
                        return (
                          <tr
                            key={`variant-${variantIndex}-student-${studentKey}`}
                            className="border-b border-gray-200 align-top last:border-b-0"
                          >
                            <td className="border-r border-gray-300 px-3 py-1.5 last:border-r-0">
                              <StudentName student={student} />
                            </td>
                            {skillColumns.map((skill) => {
                              const value = student.skills?.[skill];
                              return (
                                <td
                                  key={skill}
                                  className="border-r border-gray-300 px-3 py-1.5 last:border-r-0"
                                >
                                  {typeof value === "number" && (
                                    <TextUI
                                      variant="desc"
                                      span
                                      title={`${skill}: ${formatSkillValue(value)}`}
                                    >
                                      {truncateSkillName(skill)}:{" "}
                                      {formatSkillValue(value)}
                                    </TextUI>
                                  )}
                                </td>
                              );
                            })}
                          </tr>
                        );
                      })
                    ) : (
                      <tr className="border-b border-gray-200 last:border-b-0">
                        <td className="border-r border-gray-300 px-3 py-1.5 last:border-r-0">
                          <TextUI variant="desc" span>
                            Студенты не назначены
                          </TextUI>
                        </td>
                        {skillColumns.map((skill) => (
                          <td
                            key={skill}
                            className="border-r border-gray-300 px-3 py-1.5 last:border-r-0"
                          />
                        ))}
                      </tr>
                    )}
                  </Fragment>
                );
              })}
            </tbody>
          </table>
        </div>
      ) : (
        <div className="px-3 py-2">
          <TextUI variant="desc">Варианты не подобраны</TextUI>
        </div>
      )}

      {coverageEntries.length > 0 && (
        <div className="border-t border-gray-200 px-3 py-2">
          <TextUI variant="label" className="mb-1">
            Покрытие навыков
          </TextUI>
          <div className="flex flex-wrap gap-1">
            {coverageEntries.map(([skill, value]) => (
              <span
                key={skill}
                title={`${skill}: ${value}`}
                className="border border-gray-200 bg-gray-100 px-2 py-0.5 text-xs text-gray-700"
              >
                {truncateSkillName(skill)}: {value}
              </span>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}

function FlatResult({ result }: { result: NormalizedResult }) {
  const projects = result.flatProjects ?? [];

  return (
    <>
      <div className="flex flex-wrap gap-x-6 gap-y-1">
        {result.caseNumber !== null && (
          <TextUI variant="desc">
            Сценарий {result.caseNumber}
            {CASE_LABELS[result.caseNumber]
              ? ` (${CASE_LABELS[result.caseNumber]})`
              : ""}
          </TextUI>
        )}
        {result.solver && (
          <TextUI variant="desc">
            Решатель: {SOLVER_LABELS[result.solver] ?? result.solver}
          </TextUI>
        )}
        {result.studentsTotal !== null && (
          <TextUI variant="desc">
            Студентов: {result.studentsAssigned ?? 0} из {result.studentsTotal}
          </TextUI>
        )}
        {result.teachersTotal !== null && (
          <TextUI variant="desc">
            Преподавателей: {result.teachersAssigned ?? 0} из{" "}
            {result.teachersTotal}
          </TextUI>
        )}
        {result.maxError !== null && (
          <TextUI variant="desc">Максимальная ошибка: {result.maxError}</TextUI>
        )}
        {result.maxErrorNoisy !== null && (
          <TextUI variant="desc">
            Максимальная ошибка с шумом: {result.maxErrorNoisy}
          </TextUI>
        )}
      </div>

      {result.warnings.length > 0 && (
        <div className="border border-amber-300 bg-amber-50 p-3">
          {result.warnings.map((warning, index) => (
            <TextUI key={index} variant="desc">
              {warning}
            </TextUI>
          ))}
        </div>
      )}

      <div className="flex flex-col gap-3">
        {projects.map((project, index) => {
          // const coverageEntries = Object.entries(project.coverage ?? {});
          const teachers =
            project.teachers && project.teachers.length > 0
              ? project.teachers.map(teacherEntityLabel)
              : project.teacher_name
                ? [project.teacher_name]
                : project.teacher_id != null
                  ? [`Преподаватель #${project.teacher_id}`]
                  : [];
          return (
            <div
              key={project.project_id ?? project.id ?? index}
              className="border border-gray-300 p-4"
            >
              <div className="flex items-start justify-between gap-3">
                <TextUI variant="normal">{projectLabel(project)}</TextUI>
                <div className="flex gap-3">
                  {typeof project.sum_d === "number" && (
                    <TextUI variant="desc">Sum: {project.sum_d}</TextUI>
                  )}
                  {typeof project.weighted_sum === "number" && (
                    <TextUI variant="desc">
                      Взвешенная: {project.weighted_sum}
                    </TextUI>
                  )}
                  {typeof project.error === "number" && (
                    <TextUI variant="desc">Ошибка: {project.error}</TextUI>
                  )}
                </div>
              </div>

              <div className="mt-2">
                <TextUI variant="label" className="mb-1">
                  Преподаватели ({teachers.length})
                </TextUI>
                {teachers.length > 0 ? (
                  <ul className="list-disc list-inside">
                    {teachers.map((name, teacherIndex) => (
                      <li key={teacherIndex}>
                        <TextUI variant="desc" span>
                          {name}
                        </TextUI>
                      </li>
                    ))}
                  </ul>
                ) : (
                  <TextUI variant="desc">Преподаватель не назначен</TextUI>
                )}
              </div>

              <div className="mt-2">
                <TextUI variant="label" className="mb-1">
                  Студенты ({project.students?.length ?? 0})
                </TextUI>
                {project.students && project.students.length > 0 ? (
                  <ul className="list-disc list-inside">
                    {project.students.map((student, studentIndex) => (
                      <li key={studentIndex}>
                        <StudentName student={student} />
                      </li>
                    ))}
                  </ul>
                ) : (
                  <TextUI variant="desc">Студенты не назначены</TextUI>
                )}
              </div>

              {/* {coverageEntries.length > 0 && (
                <div className="mt-3">
                  <TextUI variant="label" className="mb-1">
                    Покрытие навыков
                  </TextUI>
                  <div className="flex flex-wrap gap-1">
                    {coverageEntries.map(([skill, value]) => (
                      <span
                        key={skill}
                        className="bg-gray-100 border border-gray-200
                          px-2 py-0.5 text-xs text-gray-700"
                      >
                        {skill}: {value}
                      </span>
                    ))}
                  </div>
                </div>
              )} */}
            </div>
          );
        })}
      </div>

      {result.unassignedStudents.length > 0 && (
        <div>
          <TextUI variant="header" className="mb-2">
            Нераспределённые студенты ({result.unassignedStudents.length})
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

      {result.unassignedTeachers.length > 0 && (
        <div>
          <TextUI variant="header" className="mb-2">
            Нераспределённые преподаватели ({result.unassignedTeachers.length})
          </TextUI>
          <ul className="list-disc list-inside">
            {result.unassignedTeachers.map((teacher, index) => (
              <li key={index}>
                <TextUI variant="desc" span>
                  {teacherEntityLabel(teacher)}
                </TextUI>
              </li>
            ))}
          </ul>
        </div>
      )}
    </>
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
            flatProjects: null,
            unassignedStudents: [],
            unassignedTeachers: [],
            studentsTotal: null,
            studentsAssigned: null,
            teachersTotal: null,
            teachersAssigned: null,
            maxError: null,
            maxErrorNoisy: null,
            caseNumber: null,
            solver: null,
            warnings: [],
          },
    [distribution],
  );

  const hasResult =
    result.flatProjects !== null ||
    result.teachers.length > 0 ||
    result.unassignedStudents.length > 0 ||
    result.unassignedTeachers.length > 0 ||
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
                >
                  {STATUS_LABELS[distribution.status]}
                </TextUI>
                <TextUI variant="desc">
                  ID: {distribution.id} · Версия модели:{" "}
                  {distribution.model_version}
                </TextUI>
                <TextUI variant="desc">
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
            <TextUI variant="error">
              Не удалось загрузить результат распределения
            </TextUI>
          ) : !distribution ? null : !hasResult ? (
            <TextUI variant="desc">
              Результат распределения пока отсутствует
            </TextUI>
          ) : result.flatProjects ? (
            <FlatResult result={result} />
          ) : (
            <>
              <div className="flex flex-wrap gap-x-6 gap-y-1">
                {result.studentsTotal !== null && (
                  <TextUI variant="desc">
                    Студентов всего: {result.studentsTotal}
                  </TextUI>
                )}
                {result.studentsAssigned !== null && (
                  <TextUI variant="desc">
                    Распределено: {result.studentsAssigned}
                  </TextUI>
                )}
                {result.maxError !== null && (
                  <TextUI variant="desc">
                    Максимальная ошибка: {result.maxError}
                  </TextUI>
                )}
                <TextUI variant="desc">
                  Проектов в результате:{" "}
                  {result.teachers.reduce(
                    (sum, teacher) => sum + teacher.projects.length,
                    0,
                  )}
                </TextUI>
              </div>

              {result.teachers.map((teacher) => (
                <div key={teacher.key}>
                  <TextUI variant="subtitle" className="mb-1">
                    {teacher.name}
                  </TextUI>

                  <div className="flex flex-col gap-2">
                    {teacher.projects.map((project, index) => (
                      <ProjectResultTable
                        key={project.project_id ?? project.id ?? index}
                        project={project}
                      />
                    ))}
                  </div>
                </div>
              ))}

              {result.unassignedStudents.length > 0 && (
                <div>
                  <TextUI variant="header" className="mb-2">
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

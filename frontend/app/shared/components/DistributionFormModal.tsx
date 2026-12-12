import { useEffect, useState, type DragEvent } from "react";
import toast from "react-hot-toast";

import {
  fetchProject,
  fetchProjects,
  type ProjectResponse,
} from "@/shared/api/projects";
import {
  fetchStudent,
  fetchStudents,
  type StudentResponse,
} from "@/shared/api/students";
import {
  fetchUser,
  fetchUsers,
  type UserListItemResponse,
  type UserResponse,
} from "@/shared/api/users";
import {
  type DistributionAlgorithm,
  type DistributionRequest,
  type DistributionResponse,
} from "@/shared/api/distributions";
import { ButtonUI } from "@/shared/components/UI/ButtonUI";
import { CheckboxUI } from "@/shared/components/UI/CheckboxUI";
import { IconUI } from "@/shared/components/UI/IconUI";
import { InputUI } from "@/shared/components/UI/InputUI";
import { ModalUI } from "@/shared/components/UI/ModalUI";
import { TextUI } from "@/shared/components/UI/TextUI";
import { TooltipUI } from "@/shared/components/UI/TooltipUI";

type SelectionKey = "projectIds" | "studentIds" | "teacherIds";

type SelectionOption = {
  id: number;
  label: string;
  hasEmptyProfile?: boolean;
  isMissing?: boolean;
  isCurrentUser?: boolean;
  skillsLoader?: () => Promise<Record<string, unknown> | null | undefined>;
};

type DistributionForm = {
  name: string;
  projectIds: number[];
  studentIds: number[];
  teacherIds: number[];
  algorithm: DistributionAlgorithm;
  unboundProjectIds: number[];
  boundProjectTeachers: Record<number, number>;
};

const emptyForm: DistributionForm = {
  name: "Новое распределение",
  projectIds: [],
  studentIds: [],
  teacherIds: [],
  algorithm: "matching-v6",
  unboundProjectIds: [],
  boundProjectTeachers: {},
};

function formFromDistribution(
  distribution: DistributionResponse | null,
  currentUser: UserResponse | null,
): DistributionForm {
  if (!distribution) {
    return {
      ...emptyForm,
      teacherIds: currentUser ? [currentUser.id] : [],
    };
  }

  return {
    name: distribution.name,
    projectIds: [...distribution.selected_project_ids],
    studentIds: [...distribution.selected_student_ids],
    teacherIds: [...distribution.selected_teacher_ids],
    algorithm: distribution.settings_set?.algorithm ?? "matching-v6",
    unboundProjectIds: [
      ...(distribution.settings_set?.unbound_project_ids ?? []),
    ],
    boundProjectTeachers: Object.fromEntries(
      Object.entries(
        distribution.settings_set?.bound_project_teacher_ids ?? {},
      ).map(([projectId, teacherId]): [number, number] => [
        Number(projectId),
        teacherId,
      ]),
    ),
  };
}

function SelectionList({
  title,
  options,
  selectedIds,
  onToggle,
  onToggleAll,
  selectAllLabel,
  emptyText,
}: {
  title: string;
  options: SelectionOption[];
  selectedIds: number[];
  onToggle: (option: SelectionOption) => void;
  onToggleAll: () => void;
  selectAllLabel: string;
  emptyText: string;
}) {
  return (
    <div className="border border-gray-300">
      <div className="flex items-center justify-between px-3 py-2 border-b border-gray-300">
        <TextUI variant="label">{title}</TextUI>
        <div className="flex items-center gap-2">
          <TextUI variant="desc">
            Выбрано: {selectedIds.length} из {options.length}
          </TextUI>
          <ButtonUI variant="link" onClick={onToggleAll}>
            {selectAllLabel}
          </ButtonUI>
        </div>
      </div>

      <div className="max-h-90 overflow-y-auto overflow-x-hidden p-2 flex flex-col items-start pb-40">
        {options.length === 0 ? (
          <TextUI variant="desc" className="p-2">
            {emptyText}
          </TextUI>
        ) : (
          options.map((option) => (
            <div key={option.id} className="flex items-center">
              <TooltipUI loader={option.skillsLoader} placement="bottom" isJSON>
                <CheckboxUI
                  value={selectedIds.includes(option.id)}
                  title={option.label}
                  tooltip={option.label}
                  color={option.isCurrentUser ? "text-lime-600" : undefined}
                  onClick={() => onToggle(option)}
                  className={` ${
                    option.hasEmptyProfile || option.isMissing
                      ? "text-red-600"
                      : ""
                  }`}
                />
              </TooltipUI>
            </div>
          ))
        )}
      </div>
    </div>
  );
}

const sortOptions = (options: SelectionOption[]) => [
  ...options.filter((option) => !option.hasEmptyProfile),
  ...options.filter((option) => option.hasEmptyProfile),
];

const selectableIds = (options: SelectionOption[]) =>
  options.filter((option) => !option.isMissing).map((o) => o.id);

export const DistributionFormModal = ({
  distribution,
  isCopy = false,
  currentUser,
  isSaving,
  onSubmit,
  onClose,
}: {
  distribution: DistributionResponse | null;
  isCopy?: boolean;
  currentUser: UserResponse | null;
  isSaving: boolean;
  onSubmit: (payload: DistributionRequest) => void;
  onClose: () => void;
}) => {
  const [form, setForm] = useState<DistributionForm>(() =>
    formFromDistribution(distribution, currentUser),
  );
  const [students, setStudents] = useState<StudentResponse[]>([]);
  const [projects, setProjects] = useState<ProjectResponse[]>([]);
  const [users, setUsers] = useState<UserListItemResponse[]>([]);
  const [isOptionsLoading, setIsOptionsLoading] = useState(true);

  useEffect(() => {
    let active = true;

    const load = async () => {
      try {
        const [studentsResponse, projectsResponse, usersResponse] =
          await Promise.all([fetchStudents(), fetchProjects(), fetchUsers()]);
        if (!active) return;
        setStudents(studentsResponse.data);
        setProjects(projectsResponse.data);
        setUsers(usersResponse.data);
      } catch {
        // Ошибка уже показана через errorValidate
      } finally {
        if (active) setIsOptionsLoading(false);
      }
    };

    void load();

    return () => {
      active = false;
    };
  }, []);

  const withMissingOptions = (
    options: SelectionOption[],
    selectedIds: number[],
  ) => {
    if (!distribution) return options;
    const knownIds = new Set(options.map((option) => option.id));
    const missingOptions = selectedIds
      .filter((id) => !knownIds.has(id))
      .map((id) => ({ id, label: `ID: ${id}`, isMissing: true }));
    return [...options, ...missingOptions];
  };

  const studentOptions = withMissingOptions(
    sortOptions(
      students.map((student) => ({
        id: student.id,
        label: student.fullname,
        hasEmptyProfile: student.has_empty_profile,
        skillsLoader: async () =>
          (await fetchStudent(student.id)).skills_set ?? null,
      })),
    ),
    form.studentIds,
  );
  const projectOptions = withMissingOptions(
    sortOptions(
      projects.map((project) => ({
        id: project.id,
        label: project.name,
        hasEmptyProfile: project.has_empty_profile,
        skillsLoader: async () =>
          (await fetchProject(project.id)).skills_set ?? null,
      })),
    ),
    form.projectIds,
  );
  const toTeacherOption = (user: UserListItemResponse): SelectionOption => ({
    id: user.id,
    label: user.fullname,
    hasEmptyProfile: user.has_empty_profile,
    skillsLoader: async () => (await fetchUser(user.id)).skills_set ?? null,
  });
  const teacherOptions = withMissingOptions(
    [
      ...(currentUser && users.some((user) => user.id === currentUser.id)
        ? [
            {
              ...toTeacherOption(
                users.find((user) => user.id === currentUser.id)!,
              ),
              isCurrentUser: true,
            },
          ]
        : currentUser
          ? [
              {
                id: currentUser.id,
                label: currentUser.fullname,
                isCurrentUser: true,
                skillsLoader: async () =>
                  (await fetchUser(currentUser.id)).skills_set ?? null,
              },
            ]
          : []),
      ...sortOptions(
        users
          .filter((user) => !(currentUser && user.id === currentUser.id))
          .map(toTeacherOption),
      ),
    ],
    form.teacherIds,
  );

  const toggleOption = (key: SelectionKey, option: SelectionOption) => {
    toggleId(key, option.id);
  };

  const assignProject = (projectId: number, teacherId: number | null) => {
    setForm((prev) => {
      const boundProjectTeachers = { ...prev.boundProjectTeachers };
      const unboundProjectIds = prev.unboundProjectIds.filter(
        (id) => id !== projectId,
      );
      if (teacherId === null) {
        delete boundProjectTeachers[projectId];
        return {
          ...prev,
          boundProjectTeachers,
          unboundProjectIds: [...unboundProjectIds, projectId],
        };
      }
      if (currentUser && teacherId === currentUser.id) {
        delete boundProjectTeachers[projectId];
        return { ...prev, boundProjectTeachers, unboundProjectIds };
      }
      boundProjectTeachers[projectId] = teacherId;
      return { ...prev, boundProjectTeachers, unboundProjectIds };
    });
  };

  const projectTeacherId = (projectId: number): number | null => {
    const boundTeacherId = form.boundProjectTeachers[projectId];
    if (boundTeacherId !== undefined) return boundTeacherId;
    if (form.unboundProjectIds.includes(projectId)) return null;
    return currentUser?.id ?? null;
  };

  const selectedTeacherOptions = teacherOptions.filter((option) =>
    form.teacherIds.includes(option.id),
  );
  const selectedProjectOptions = projectOptions.filter((option) =>
    form.projectIds.includes(option.id),
  );
  const projectsByTeacher = new Map<number, SelectionOption[]>();
  const unboundProjectOptions: SelectionOption[] = [];
  const selectedTeacherIds = new Set(selectedTeacherOptions.map((o) => o.id));
  for (const option of selectedProjectOptions) {
    const teacherId = projectTeacherId(option.id);
    if (teacherId !== null && selectedTeacherIds.has(teacherId)) {
      const list = projectsByTeacher.get(teacherId) ?? [];
      list.push(option);
      projectsByTeacher.set(teacherId, list);
    } else {
      unboundProjectOptions.push(option);
    }
  }

  const unbindAllFromTeacher = (teacherId: number) => {
    const projectIds = (projectsByTeacher.get(teacherId) ?? []).map(
      (option) => option.id,
    );
    setForm((prev) => {
      const boundProjectTeachers = { ...prev.boundProjectTeachers };
      const movedIds = new Set(projectIds);
      for (const projectId of projectIds) {
        delete boundProjectTeachers[projectId];
      }
      return {
        ...prev,
        boundProjectTeachers,
        unboundProjectIds: [
          ...new Set([
            ...prev.unboundProjectIds.filter((id) => !movedIds.has(id)),
            ...projectIds,
          ]),
        ],
      };
    });
  };

  const handleProjectDrop = (
    event: DragEvent<HTMLElement>,
    teacherId: number | null,
  ) => {
    event.preventDefault();
    const rawProjectId = event.dataTransfer.getData("projectId");
    const projectId = Number(rawProjectId);
    if (
      rawProjectId !== "" &&
      Number.isInteger(projectId) &&
      form.projectIds.includes(projectId)
    ) {
      assignProject(projectId, teacherId);
    }
  };

  const dragProps = (projectId: number) => ({
    draggable: true,
    onDragStart: (event: DragEvent<HTMLElement>) => {
      event.dataTransfer.setData("projectId", String(projectId));
      event.dataTransfer.effectAllowed = "move";
    },
  });

  const renderProjectChip = (option: SelectionOption) => (
    <div
      key={option.id}
      {...dragProps(option.id)}
      className={`flex items-center gap-1 border border-gray-300 rounded px-2 py-1 bg-white cursor-grab select-none hover:border-blue-400 ${
        option.hasEmptyProfile || option.isMissing ? "text-red-600" : ""
      }`}
    >
      <IconUI name="folder" size="16px" className="text-gray-500" />
      <TextUI variant="desc">{option.label}</TextUI>
    </div>
  );

  const toggleId = (key: SelectionKey, id: number) => {
    setForm((prev) => {
      const ids = prev[key];
      return {
        ...prev,
        [key]: ids.includes(id)
          ? ids.filter((item) => item !== id)
          : [...ids, id],
      };
    });
  };

  const toggleAllIds = (key: SelectionKey, ids: number[]) => {
    setForm((prev) => {
      const allSelected = ids.every((id) => prev[key].includes(id));
      return {
        ...prev,
        [key]: allSelected
          ? prev[key].filter((id) => !ids.includes(id))
          : [...new Set([...prev[key], ...ids])],
      };
    });
  };

  const handleSave = () => {
    if (!form.name.trim()) {
      toast.error("Введите название распределения");
      return;
    }
    if (form.projectIds.length === 0) {
      toast.error("Выберите хотя бы один проект");
      return;
    }
    if (form.studentIds.length === 0) {
      toast.error("Выберите хотя бы одного студента");
      return;
    }

    onSubmit({
      name: form.name.trim(),
      selected_project_ids: form.projectIds,
      selected_student_ids: form.studentIds,
      selected_teacher_ids:
        form.teacherIds.length > 0
          ? form.teacherIds
          : currentUser
            ? [currentUser.id]
            : [],
      settings_set: {
        algorithm: form.algorithm,
        unbound_project_ids: form.unboundProjectIds.filter(
          (id) =>
            form.projectIds.includes(id) &&
            form.boundProjectTeachers[id] === undefined,
        ),
        bound_project_teacher_ids: Object.fromEntries(
          Object.entries(form.boundProjectTeachers)
            .map(([projectId, teacherId]): [number, number] => [
              Number(projectId),
              teacherId,
            ])
            .filter(
              ([projectId, teacherId]) =>
                form.projectIds.includes(projectId) &&
                form.teacherIds.includes(teacherId),
            ),
        ),
      },
    });
  };

  return (
    <ModalUI
      title={
        distribution && !isCopy
          ? "Редактирование распределения"
          : "Новое распределение"
      }
      onClose={onClose}
      className="max-w-7xl max-h-[90vh]"
    >
      <div className="flex flex-col gap-4 w-full">
        <div>
          <TextUI variant="label">Название</TextUI>
          <InputUI
            value={form.name}
            onChange={(event) =>
              setForm((prev) => ({ ...prev, name: event.target.value }))
            }
            placeholder="Название распределения"
          />
        </div>

        <div className="flex gap-2">
          <ButtonUI onClick={handleSave} disabled={isSaving} className="flex-1">
            {isSaving ? "Сохранение..." : "Сохранить"}
          </ButtonUI>
          <ButtonUI variant="secondary" onClick={onClose} className="flex-1">
            Отмена
          </ButtonUI>
        </div>

        <div className="grid grid-cols-3 gap-4 w-full">
          <SelectionList
            title="Студенты"
            options={studentOptions}
            selectedIds={form.studentIds}
            onToggle={(option) => toggleOption("studentIds", option)}
            onToggleAll={() =>
              toggleAllIds("studentIds", selectableIds(studentOptions))
            }
            selectAllLabel="Выбрать всех"
            emptyText={isOptionsLoading ? "Загрузка..." : "Студентов пока нет"}
          />

          <SelectionList
            title="Проекты"
            options={projectOptions}
            selectedIds={form.projectIds}
            onToggle={(option) => toggleOption("projectIds", option)}
            onToggleAll={() =>
              toggleAllIds("projectIds", selectableIds(projectOptions))
            }
            selectAllLabel="Выбрать все"
            emptyText={
              isOptionsLoading ? "Загрузка..." : "Созданных проектов пока нет"
            }
          />

          <SelectionList
            title="Преподаватели"
            options={teacherOptions}
            selectedIds={form.teacherIds}
            onToggle={(option) => toggleOption("teacherIds", option)}
            onToggleAll={() =>
              toggleAllIds("teacherIds", selectableIds(teacherOptions))
            }
            selectAllLabel="Выбрать всех"
            emptyText={
              isOptionsLoading ? "Загрузка..." : "Преподаватель не загружен"
            }
          />
        </div>

        <div>
          <div className="flex items-center gap-2">
            <IconUI name="person" size="20px" className="text-gray-600" />
            <TextUI variant="label">Привязка проектов к преподавателям</TextUI>
          </div>
          <TextUI variant="desc">
            Перетащите проект на преподавателя, чтобы закрепить его за ним, или
            в зону непривязанных, чтобы преподаватель подбирался автоматически
          </TextUI>
          {selectedTeacherOptions.length === 0 ? (
            <TextUI variant="desc" className="p-2">
              Выберите хотя бы одного преподавателя
            </TextUI>
          ) : (
            <div className="flex gap-2 flex-wrap">
              {selectedTeacherOptions.map((teacher) => {
                const teacherProjects = projectsByTeacher.get(teacher.id) ?? [];
                return (
                  <div
                    key={teacher.id}
                    className="border border-gray-300 flex-1 min-w-48 bg-white"
                    onDragOver={(event) => event.preventDefault()}
                    onDrop={(event) => handleProjectDrop(event, teacher.id)}
                  >
                    <div className="px-3 py-2 border-b border-gray-300 bg-gray-100 flex items-center justify-between gap-2">
                      <div className="flex items-center gap-1 min-w-0">
                        <IconUI
                          name="account_circle"
                          size="24px"
                          className="text-blue-700"
                        />
                        <TextUI variant="label" className="truncate">
                          {teacher.label}
                        </TextUI>
                      </div>
                      <ButtonUI
                        variant="icon"
                        disabled={teacherProjects.length === 0}
                        title="Отвязать все проекты"
                        tooltip="Отвязать все проекты"
                        onClick={() => unbindAllFromTeacher(teacher.id)}
                      >
                        <IconUI name="link_off" size="24px" />
                      </ButtonUI>
                    </div>
                    <div className="p-2 flex flex-col gap-1 min-h-16">
                      {teacherProjects.length === 0 ? (
                        <TextUI variant="desc">Нет проектов</TextUI>
                      ) : (
                        teacherProjects.map(renderProjectChip)
                      )}
                    </div>
                  </div>
                );
              })}
            </div>
          )}
          <div
            className="border border-dashed border-gray-400 mt-2"
            onDragOver={(event) => event.preventDefault()}
            onDrop={(event) => handleProjectDrop(event, null)}
          >
            <div className="px-3 py-2 border-b border-gray-300 bg-gray-50 flex items-center gap-1">
              <IconUI
                name="help_outline"
                size="24px"
                className="text-gray-500"
              />
              <TextUI variant="label">
                Непривязанные проекты ({unboundProjectOptions.length})
              </TextUI>
            </div>
            <div className="p-2 flex flex-wrap gap-1 min-h-16">
              {unboundProjectOptions.length === 0 ? (
                <TextUI variant="desc">Нет непривязанных проектов</TextUI>
              ) : (
                unboundProjectOptions.map(renderProjectChip)
              )}
            </div>
          </div>
        </div>

        <div>
          <TextUI variant="label">Алгоритм распределения</TextUI>
          <div className="grid grid-cols-3 gap-2">
            <ButtonUI
              variant={
                form.algorithm === "matching-v6" ? "primary" : "secondary"
              }
              onClick={() =>
                setForm((prev) => ({ ...prev, algorithm: "matching-v6" }))
              }
            >
              v6: уникальность по вариантам
            </ButtonUI>
            <ButtonUI
              variant={
                form.algorithm === "matching-v5" ? "primary" : "secondary"
              }
              onClick={() =>
                setForm((prev) => ({ ...prev, algorithm: "matching-v5" }))
              }
            >
              v5: уникальность внутри проекта
            </ButtonUI>
            <ButtonUI
              variant={
                form.algorithm === "matching-v4" ? "primary" : "secondary"
              }
              onClick={() =>
                setForm((prev) => ({ ...prev, algorithm: "matching-v4" }))
              }
            >
              v4: глобально уникальные
            </ButtonUI>
          </div>
        </div>
      </div>
    </ModalUI>
  );
};

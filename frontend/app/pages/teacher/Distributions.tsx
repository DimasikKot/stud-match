import { useEffect, useState } from "react";
import toast from "react-hot-toast";

import {
  createDistribution,
  deleteDistribution,
  fetchDistribution,
  fetchDistributions,
  runDistribution,
  updateDistribution,
  type DistributionResponse,
  type DistributionStatusValue,
} from "@/shared/api/distributions";
import { fetchProjects, type ProjectResponse } from "@/shared/api/projects";
import { fetchStudents, type StudentResponse } from "@/shared/api/students";
import {
  fetchUsers,
  getCurrentUser,
  type UserResponse,
} from "@/shared/api/users";
import { DistributionDetailsModal } from "@/shared/components/DistributionDetailsModal";
import { PageLayout } from "@/shared/components/Layouts/PageLayout";
import { ButtonUI } from "@/shared/components/UI/ButtonUI";
import { CheckboxUI } from "@/shared/components/UI/CheckboxUI";
import { InputUI } from "@/shared/components/UI/InputUI";
import { TextUI } from "@/shared/components/UI/TextUI";
import { TooltipUI } from "@/shared/components/UI/TooltipUI";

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

type SelectionKey = "projectIds" | "studentIds" | "teacherIds";

type SelectionOption = {
  id: number;
  label: string;
  hasEmptyProfile?: boolean;
  skills_set?: Record<string, unknown>;
};

type DistributionForm = {
  name: string;
  projectIds: number[];
  studentIds: number[];
  teacherIds: number[];
};

const emptyForm: DistributionForm = {
  name: "Новое распределение",
  projectIds: [],
  studentIds: [],
  teacherIds: [],
};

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
            <TooltipUI
              key={option.id}
              content={option.skills_set}
              placement="bottom"
              isJSON
            >
              <CheckboxUI
                key={option.id}
                value={selectedIds.includes(option.id)}
                title={option.label}
                onClick={() => onToggle(option)}
                className={option.hasEmptyProfile ? "text-red-600" : undefined}
              />
            </TooltipUI>
          ))
        )}
      </div>
    </div>
  );
}

function hasResult(result: DistributionResponse["result_set"]): boolean {
  if (Array.isArray(result)) {
    return result.length > 0;
  }
  return Object.keys(result).length > 0;
}

function formatResult(result: DistributionResponse["result_set"]): string {
  if (Array.isArray(result)) {
    return `Записей: ${result.length}`;
  }
  return `Записей: ${Object.keys(result).length}`;
}

export default function Distributions() {
  const [currentUser, setCurrentUser] = useState<UserResponse | null>(null);
  const [users, setUsers] = useState<UserResponse[]>([]);
  const [students, setStudents] = useState<StudentResponse[]>([]);
  const [projects, setProjects] = useState<ProjectResponse[]>([]);
  const [distributions, setDistributions] = useState<DistributionResponse[]>(
    [],
  );
  const [isLoading, setIsLoading] = useState(true);
  const [hasError, setHasError] = useState(false);

  const [showForm, setShowForm] = useState(false);
  const [editingDistribution, setEditingDistribution] =
    useState<DistributionResponse | null>(null);
  const [form, setForm] = useState<DistributionForm>(emptyForm);
  const [isSaving, setIsSaving] = useState(false);
  const [runningId, setRunningId] = useState<number | null>(null);
  const [viewingDistribution, setViewingDistribution] =
    useState<DistributionResponse | null>(null);
  const [isViewLoading, setIsViewLoading] = useState(false);
  const [hasViewError, setHasViewError] = useState(false);

  useEffect(() => {
    let active = true;

    const load = async () => {
      try {
        const user = await getCurrentUser();
        if (!active) return;

        const [
          studentsResponse,
          projectsResponse,
          distributionsResponse,
          usersResponse,
        ] = await Promise.all([
          fetchStudents(),
          fetchProjects(),
          fetchDistributions(),
          fetchUsers(),
        ]);

        if (!active) return;
        setCurrentUser(user);
        setStudents(studentsResponse.data);
        setProjects(projectsResponse.data);
        setDistributions(distributionsResponse.data);
        setUsers(usersResponse.data);
      } catch {
        if (active) setHasError(true);
      } finally {
        if (active) setIsLoading(false);
      }
    };

    void load();

    return () => {
      active = false;
    };
  }, []);

  const hasEmptySkills = (skillsSet?: Record<string, unknown>) =>
    !skillsSet || Object.keys(skillsSet).length === 0;

  const sortOptions = (options: SelectionOption[]) => [
    ...options.filter((option) => !option.hasEmptyProfile),
    ...options.filter((option) => option.hasEmptyProfile),
  ];

  const studentOptions = sortOptions(
    students.map((student) => ({
      id: student.id,
      label: student.fullname,
      hasEmptyProfile: hasEmptySkills(student.skills_set),
      skills_set: student.skills_set,
    })),
  );
  const projectOptions = sortOptions(
    projects.map((project) => ({
      id: project.id,
      label: project.name,
      hasEmptyProfile: hasEmptySkills(project.skills_set),
      skills_set: project.skills_set,
    })),
  );
  const toTeacherOption = (user: UserResponse): SelectionOption => ({
    id: user.id,
    label: user.fullname,
    hasEmptyProfile: hasEmptySkills(user.skills_set),
    skills_set: user.skills_set,
  });
  const teacherOptions = [
    ...users.filter((user) => user.role === "admin").map(toTeacherOption),
    ...sortOptions(
      users.filter((user) => user.role !== "admin").map(toTeacherOption),
    ),
  ];

  const openCreateForm = () => {
    setEditingDistribution(null);
    setForm({
      ...emptyForm,
      teacherIds: currentUser ? [currentUser.id] : [],
    });
    setShowForm(true);
  };

  const openEditForm = (distribution: DistributionResponse) => {
    setEditingDistribution(distribution);
    setForm({
      name: distribution.name,
      projectIds: [...distribution.selected_project_ids],
      studentIds: [...distribution.selected_student_ids],
      teacherIds: [...distribution.selected_teacher_ids],
    });
    setShowForm(true);
  };

  const toggleOption = (key: SelectionKey, option: SelectionOption) => {
    if (option.hasEmptyProfile && !form[key].includes(option.id)) {
      toast.error("Цифровой профиль пуст");
      return;
    }
    toggleId(key, option.id);
  };

  const selectableIds = (options: SelectionOption[]) =>
    options.filter((option) => !option.hasEmptyProfile).map((o) => o.id);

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
    setForm((prev) => ({
      ...prev,
      [key]: prev[key].length === ids.length ? [] : ids,
    }));
  };

  const handleSave = async () => {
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

    const payload = {
      name: form.name.trim(),
      selected_project_ids: form.projectIds,
      selected_student_ids: form.studentIds,
      selected_teacher_ids:
        form.teacherIds.length > 0
          ? form.teacherIds
          : currentUser
            ? [currentUser.id]
            : [],
    };

    setIsSaving(true);
    try {
      if (editingDistribution) {
        const updated = await updateDistribution(
          editingDistribution.id,
          payload,
        );
        setDistributions((prev) =>
          prev.map((item) => (item.id === updated.id ? updated : item)),
        );
        toast.success("Распределение обновлено");
      } else {
        const created = await createDistribution(payload);
        setDistributions((prev) => [created, ...prev]);
        toast.success("Распределение создано");
      }

      setEditingDistribution(null);
      setForm(emptyForm);
      setShowForm(false);
    } catch {
      return;
    } finally {
      setIsSaving(false);
    }
  };

  const handleDelete = async (distribution: DistributionResponse) => {
    try {
      await deleteDistribution(distribution.id);
      setDistributions((prev) =>
        prev.filter((item) => item.id !== distribution.id),
      );
      toast.success("Распределение удалено");
    } catch {
      return;
    }
  };

  const handleView = async (distribution: DistributionResponse) => {
    setViewingDistribution(distribution);
    setIsViewLoading(true);
    setHasViewError(false);
    try {
      const fresh = await fetchDistribution(distribution.id);
      setViewingDistribution(fresh);
      setDistributions((prev) =>
        prev.map((item) => (item.id === fresh.id ? fresh : item)),
      );
    } catch {
      setHasViewError(true);
    } finally {
      setIsViewLoading(false);
    }
  };

  const handleRun = async (distribution: DistributionResponse) => {
    setRunningId(distribution.id);
    try {
      const updated = await runDistribution(distribution.id);
      setDistributions((prev) =>
        prev.map((item) => (item.id === updated.id ? updated : item)),
      );
      toast.success("Распределение отправлено в очередь");
    } catch {
      return;
    } finally {
      setRunningId(null);
    }
  };

  return (
    <PageLayout title="Распределения">
      <div className="grid grid-cols-2 items-center justify-between mb-4">
        <TextUI variant="header">Распределения ({distributions.length})</TextUI>

        <ButtonUI onClick={openCreateForm}>Создать распределение</ButtonUI>
      </div>

      {showForm && (
        <div className="bg-white border border-gray-300 p-4 mb-6">
          <TextUI variant="subtitle" className="mb-3">
            {editingDistribution
              ? "Редактирование распределения"
              : "Новое распределение"}
          </TextUI>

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
                emptyText="Студентов пока нет"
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
                emptyText="Созданных проектов пока нет"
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
                emptyText="Преподаватель не загружен"
              />
            </div>

            <div className="flex gap-2">
              <ButtonUI
                onClick={handleSave}
                disabled={isSaving}
                className="flex-1"
              >
                {isSaving ? "Сохранение..." : "Сохранить"}
              </ButtonUI>
              <ButtonUI
                variant="secondary"
                onClick={() => {
                  setShowForm(false);
                  setEditingDistribution(null);
                  setForm(emptyForm);
                }}
                className="flex-1"
              >
                Отмена
              </ButtonUI>
            </div>
          </div>
        </div>
      )}

      {isLoading ? (
        <div className="bg-white border border-gray-300 text-center">
          <TextUI variant="desc">Загрузка...</TextUI>
        </div>
      ) : hasError ? (
        <div className="bg-white border border-gray-300 text-center">
          <TextUI variant="desc">Не удалось загрузить распределения</TextUI>
        </div>
      ) : distributions.length === 0 ? (
        <div className="bg-white border border-gray-300 text-center">
          <TextUI variant="desc">Распределений пока нет</TextUI>
        </div>
      ) : (
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
          {distributions.map((distribution) => (
            <div
              key={distribution.id}
              className="bg-white border border-gray-300 p-4"
            >
              <div className="flex items-start justify-between gap-3">
                <TextUI variant="normal" title={distribution.name}>
                  <span className="line-clamp-2">{distribution.name}</span>
                </TextUI>
                <TextUI
                  variant="label"
                  className={STATUS_CLASSES[distribution.status]}
                >
                  {STATUS_LABELS[distribution.status]}
                </TextUI>
              </div>

              <TextUI variant="desc" className="mt-2">
                Студентов: {distribution.selected_student_ids.length}, проектов:{" "}
                {distribution.selected_project_ids.length}, преподавателей:{" "}
                {distribution.selected_teacher_ids.length}
              </TextUI>

              <TextUI variant="desc" className="mt-1">
                Обновлено:{" "}
                {new Date(distribution.updated_at).toLocaleDateString("ru-RU")}
              </TextUI>

              {hasResult(distribution.result_set) && (
                <TextUI variant="desc" className="mt-2 line-clamp-3">
                  Результат: {formatResult(distribution.result_set)}
                </TextUI>
              )}

              <div className="flex flex-wrap gap-1 mt-3">
                <div className="flex justify-between gap-2 w-full">
                  <ButtonUI
                    variant="link"
                    onClick={() => openEditForm(distribution)}
                  >
                    Изменить
                  </ButtonUI>

                  <ButtonUI
                    variant="link"
                    onClick={() => handleView(distribution)}
                  >
                    Просмотр
                  </ButtonUI>

                  <ButtonUI
                    variant="link"
                    onClick={() => handleDelete(distribution)}
                    className="text-red-600 hover:text-red-800"
                  >
                    Удалить
                  </ButtonUI>
                </div>

                <ButtonUI
                  onClick={() => handleRun(distribution)}
                  disabled={
                    runningId === distribution.id ||
                    distribution.status === "queued" ||
                    distribution.status === "distributing"
                  }
                  className="ml-auto"
                >
                  {runningId === distribution.id ? "Отправка..." : "Запустить"}
                </ButtonUI>
              </div>
            </div>
          ))}
        </div>
      )}

      {viewingDistribution && (
        <DistributionDetailsModal
          distribution={viewingDistribution}
          isLoading={isViewLoading}
          hasError={hasViewError}
          onClose={() => {
            setViewingDistribution(null);
            setHasViewError(false);
          }}
        />
      )}
    </PageLayout>
  );
}

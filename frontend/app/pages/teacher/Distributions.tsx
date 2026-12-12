import { useEffect, useState, type ReactNode } from "react";
import toast from "react-hot-toast";

import {
  createDistribution,
  deleteDistribution,
  fetchDistribution,
  fetchDistributions,
  runDistribution,
  updateDistribution,
  type DistributionAlgorithm,
  type DistributionResponse,
} from "@/shared/api/distributions";
import { fetchProjects, type ProjectResponse } from "@/shared/api/projects";
import { fetchStudents, type StudentResponse } from "@/shared/api/students";
import {
  fetchUsers,
  getCurrentUser,
  type UserResponse,
} from "@/shared/api/users";
import { DistributionCard } from "@/shared/components/DistributionCard";
import { DistributionDetailsModal } from "@/shared/components/DistributionDetailsModal";
import { PageLayout } from "@/shared/components/Layouts/PageLayout";
import { ButtonUI } from "@/shared/components/UI/ButtonUI";
import { CheckboxUI } from "@/shared/components/UI/CheckboxUI";
import { InputUI } from "@/shared/components/UI/InputUI";
import { TextUI } from "@/shared/components/UI/TextUI";
import { TooltipUI } from "@/shared/components/UI/TooltipUI";

type SelectionKey = "projectIds" | "studentIds" | "teacherIds";

type SelectionOption = {
  id: number;
  label: string;
  hasEmptyProfile?: boolean;
  isMissing?: boolean;
  skills_set?: Record<string, unknown>;
};

type DistributionForm = {
  name: string;
  projectIds: number[];
  studentIds: number[];
  teacherIds: number[];
  algorithm: DistributionAlgorithm;
  unboundProjectIds: number[];
};

const emptyForm: DistributionForm = {
  name: "Новое распределение",
  projectIds: [],
  studentIds: [],
  teacherIds: [],
  algorithm: "matching-v6",
  unboundProjectIds: [],
};

function SelectionList({
  title,
  options,
  selectedIds,
  onToggle,
  onToggleAll,
  selectAllLabel,
  emptyText,
  renderExtra,
}: {
  title: string;
  options: SelectionOption[];
  selectedIds: number[];
  onToggle: (option: SelectionOption) => void;
  onToggleAll: () => void;
  selectAllLabel: string;
  emptyText: string;
  renderExtra?: (option: SelectionOption) => ReactNode;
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
              <TooltipUI content={option.skills_set} placement="bottom" isJSON>
                <CheckboxUI
                  value={selectedIds.includes(option.id)}
                  title={option.label}
                  onClick={() => onToggle(option)}
                  className={
                    option.hasEmptyProfile || option.isMissing
                      ? "text-red-600"
                      : undefined
                  }
                />
              </TooltipUI>
              {renderExtra?.(option)}
            </div>
          ))
        )}
      </div>
    </div>
  );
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

  useEffect(() => {
    const interval = setInterval(() => {
      fetchDistributions()
        .then((response) => setDistributions(response.data))
        .catch(() => {});
    }, 10000);

    return () => clearInterval(interval);
  }, []);

  const hasEmptySkills = (skillsSet?: Record<string, unknown>) =>
    !skillsSet || Object.keys(skillsSet).length === 0;

  const sortOptions = (options: SelectionOption[]) => [
    ...options.filter((option) => !option.hasEmptyProfile),
    ...options.filter((option) => option.hasEmptyProfile),
  ];

  const withMissingOptions = (
    options: SelectionOption[],
    selectedIds: number[],
  ) => {
    if (!editingDistribution) return options;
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
        hasEmptyProfile: hasEmptySkills(student.skills_set),
        skills_set: student.skills_set,
      })),
    ),
    editingDistribution?.selected_student_ids ?? [],
  );
  const projectOptions = withMissingOptions(
    sortOptions(
      projects.map((project) => ({
        id: project.id,
        label: project.name,
        hasEmptyProfile: hasEmptySkills(project.skills_set),
        skills_set: project.skills_set,
      })),
    ),
    editingDistribution?.selected_project_ids ?? [],
  );
  const toTeacherOption = (user: UserResponse): SelectionOption => ({
    id: user.id,
    label: user.fullname,
    hasEmptyProfile: hasEmptySkills(user.skills_set),
    skills_set: user.skills_set,
  });
  const teacherOptions = withMissingOptions(
    [
      ...users.filter((user) => user.role === "admin").map(toTeacherOption),
      ...sortOptions(
        users.filter((user) => user.role !== "admin").map(toTeacherOption),
      ),
    ],
    editingDistribution?.selected_teacher_ids ?? [],
  );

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
      algorithm: distribution.settings_set?.algorithm ?? "matching-v6",
      unboundProjectIds: [
        ...(distribution.settings_set?.unbound_project_ids ?? []),
      ],
    });
    setShowForm(true);
  };

  const toggleOption = (key: SelectionKey, option: SelectionOption) => {
    toggleId(key, option.id);
  };

  const selectableIds = (options: SelectionOption[]) =>
    options.filter((option) => !option.isMissing).map((o) => o.id);

  const toggleUnboundProject = (id: number) => {
    setForm((prev) => ({
      ...prev,
      unboundProjectIds: prev.unboundProjectIds.includes(id)
        ? prev.unboundProjectIds.filter((item) => item !== id)
        : [...prev.unboundProjectIds, id],
    }));
  };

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
      settings_set: {
        algorithm: form.algorithm,
        unbound_project_ids: form.unboundProjectIds.filter((id) =>
          form.projectIds.includes(id),
        ),
      },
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
                renderExtra={(option) => (
                  <TooltipUI
                    content="Привязан к преподавателю. Снимите галочку, чтобы автоматически подобрать преподавателя из выбранных по навыкам"
                    placement="bottom"
                  >
                    <CheckboxUI
                      value={!form.unboundProjectIds.includes(option.id)}
                      onClick={() => toggleUnboundProject(option.id)}
                    />
                  </TooltipUI>
                )}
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
            <DistributionCard
              key={distribution.id}
              distribution={distribution}
              isRunning={runningId === distribution.id}
              onEdit={openEditForm}
              onView={handleView}
              onDelete={handleDelete}
              onRun={handleRun}
            />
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

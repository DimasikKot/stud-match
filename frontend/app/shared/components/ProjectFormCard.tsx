import { useState } from "react";
import toast from "react-hot-toast";

import type { SkillResponse } from "@/shared/api/skills";
import type {
  ProjectDetailResponse,
  ProjectRequest,
} from "@/shared/api/projects";
import { skillsSetToLevels } from "@/shared/utils/skillsSet";
import { SkillsPicker } from "./SkillsPicker";
import { ButtonUI } from "./UI/ButtonUI";
import { InputUI } from "./UI/InputUI";
import { TextUI } from "./UI/TextUI";

const emptyForm = {
  name: "",
  description: "",
  minStudents: "",
  maxStudents: "",
  skillLevels: {} as Record<string, number>,
};

const parseStudents = (value: string): number | null => {
  const trimmed = value.trim();
  if (!trimmed) return null;
  const parsed = Number.parseInt(trimmed, 10);
  return Number.isNaN(parsed) ? null : parsed;
};

export const ProjectFormCard = ({
  project,
  skills,
  isSaving,
  onSave,
  onCancel,
}: {
  project?: ProjectDetailResponse | null;
  skills: SkillResponse[];
  isSaving: boolean;
  onSave: (payload: ProjectRequest) => void;
  onCancel: () => void;
}) => {
  const [form, setForm] = useState(() => {
    if (!project) return emptyForm;
    const constraints = project.constraints_set ?? {};
    return {
      name: project.name,
      description: project.description,
      minStudents:
        typeof constraints.min_students === "number"
          ? String(constraints.min_students)
          : "",
      maxStudents:
        typeof constraints.max_students === "number"
          ? String(constraints.max_students)
          : "",
      skillLevels: skillsSetToLevels(project.skills_set),
    };
  });

  const handleSave = () => {
    if (!form.name.trim()) {
      toast.error("Заполните название");
      return;
    }

    const minStudents = parseStudents(form.minStudents);
    const maxStudents = parseStudents(form.maxStudents);
    if (
      minStudents !== null &&
      maxStudents !== null &&
      minStudents > maxStudents
    ) {
      toast.error("Минимум студентов не может быть больше максимума");
      return;
    }

    onSave({
      name: form.name.trim(),
      description: form.description.trim(),
      constraints_set: {
        ...(minStudents !== null ? { min_students: minStudents } : {}),
        ...(maxStudents !== null ? { max_students: maxStudents } : {}),
      },
      skills_set: form.skillLevels,
    });
  };

  return (
    <div className="bg-white border border-gray-300 p-4 mb-6">
      <TextUI variant="subtitle" className="mb-3">
        {project ? "Редактирование проекта" : "Новый проект"}
      </TextUI>

      <div className="flex flex-col gap-3 max-w-xl">
        <InputUI
          value={form.name}
          onChange={(event) =>
            setForm((prev) => ({ ...prev, name: event.target.value }))
          }
          placeholder="Название проекта"
        />

        <InputUI
          value={form.description}
          onChange={(event) =>
            setForm((prev) => ({ ...prev, description: event.target.value }))
          }
          isArea
          rows={3}
          placeholder="Описание проекта"
        />

        <div className="flex gap-3">
          <div className="flex-1">
            <TextUI variant="label">Минимум студентов</TextUI>

            <InputUI
              value={form.minStudents}
              onChange={(event) =>
                setForm((prev) => ({
                  ...prev,
                  minStudents: event.target.value,
                }))
              }
              placeholder="Не задано"
            />
          </div>

          <div className="flex-1">
            <TextUI variant="label">Максимум студентов</TextUI>

            <InputUI
              value={form.maxStudents}
              onChange={(event) =>
                setForm((prev) => ({
                  ...prev,
                  maxStudents: event.target.value,
                }))
              }
              placeholder="Не задано"
            />
          </div>
        </div>

        <div>
          <TextUI variant="label">Навыки</TextUI>

          <SkillsPicker
            skills={skills}
            value={form.skillLevels}
            onChange={(levels) =>
              setForm((prev) => ({ ...prev, skillLevels: levels }))
            }
          />
        </div>

        <div className="flex gap-2">
          <ButtonUI onClick={handleSave} disabled={isSaving} className="flex-1">
            {isSaving ? "Сохранение..." : "Сохранить"}
          </ButtonUI>

          <ButtonUI variant="secondary" onClick={onCancel} className="flex-1">
            Отмена
          </ButtonUI>
        </div>
      </div>
    </div>
  );
};

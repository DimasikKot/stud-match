import { useState } from "react";

import type { SkillResponse } from "@/shared/api/skills";
import type { UserResponse } from "@/shared/api/users";
import { skillsSetToLevels } from "@/shared/utils/skillsSet";
import { SkillsPicker } from "./SkillsPicker";
import { ButtonUI } from "./UI/ButtonUI";
import { InputUI } from "./UI/InputUI";
import { TextUI } from "./UI/TextUI";

const ROLE_LABELS: Record<string, string> = {
  admin: "Администратор",
  teacher: "Преподаватель",
};

export type TeacherEditPayload = {
  fullname: string;
  email: string;
  role: string;
  skills_set: Record<string, number>;
};

export const TeacherEditCard = ({
  user,
  skills,
  isSaving,
  isFirstAdmin,
  onSave,
  onCancel,
}: {
  user: UserResponse;
  skills: SkillResponse[];
  isSaving: boolean;
  isFirstAdmin: boolean;
  onSave: (payload: TeacherEditPayload) => void;
  onCancel: () => void;
}) => {
  const [form, setForm] = useState({
    fullname: user.fullname,
    email: user.email,
    role: user.role,
    skillLevels: skillsSetToLevels(user.skills_set),
  });

  return (
    <div className="bg-white border border-gray-300 p-4 flex flex-col gap-3">
      <TextUI variant="subtitle">Редактирование</TextUI>

      <InputUI
        value={form.fullname}
        onChange={(event) =>
          setForm((prev) => ({ ...prev, fullname: event.target.value }))
        }
        placeholder="ФИО"
      />

      <InputUI
        value={form.email}
        onChange={(event) =>
          setForm((prev) => ({ ...prev, email: event.target.value }))
        }
        type="email"
        placeholder="Почта"
      />

      {!isFirstAdmin && (
        <div className="flex gap-2">
          {(["teacher", "admin"] as const).map((role) => (
            <ButtonUI
              key={role}
              variant={form.role === role ? "primary" : "secondary"}
              onClick={() => setForm((prev) => ({ ...prev, role }))}
              className="flex-1"
            >
              {ROLE_LABELS[role]}
            </ButtonUI>
          ))}
        </div>
      )}

      <SkillsPicker
        skills={skills}
        value={form.skillLevels}
        onChange={(levels) =>
          setForm((prev) => ({ ...prev, skillLevels: levels }))
        }
      />

      <div className="flex gap-2">
        <ButtonUI
          onClick={() =>
            onSave({
              fullname: form.fullname,
              email: form.email,
              role: form.role,
              skills_set: form.skillLevels,
            })
          }
          disabled={isSaving}
          className="flex-1"
        >
          {isSaving ? "Сохранение..." : "Сохранить"}
        </ButtonUI>

        <ButtonUI variant="secondary" onClick={onCancel} className="flex-1">
          Отмена
        </ButtonUI>
      </div>
    </div>
  );
};

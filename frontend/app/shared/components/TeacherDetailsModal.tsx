import type { UserResponse } from "@/shared/api/users";
import { skillsSetToLevels } from "@/shared/utils/skillsSet";
import { ModalUI } from "@/shared/components/UI/ModalUI";
import { TextUI } from "@/shared/components/UI/TextUI";

const ROLE_LABELS: Record<string, string> = {
  admin: "Администратор",
  teacher: "Преподаватель",
};

export const TeacherDetailsModal = ({
  user,
  onClose,
}: {
  user: UserResponse | null;
  onClose: () => void;
}) => {
  const skills = user ? Object.entries(skillsSetToLevels(user.skills_set)) : [];

  return (
    <ModalUI
      title={user ? user.fullname : "Пользователь"}
      subtitle={user ? `ID: ${user.id}` : undefined}
      onClose={onClose}
      className="max-w-2xl"
    >
      {user ? (
        <div className="flex flex-col gap-4">
          <div>
            <TextUI variant="label">Почта</TextUI>
            <TextUI variant="desc" className="mt-1">
              {user.email}
            </TextUI>
          </div>

          <div>
            <TextUI variant="label">Роль</TextUI>
            <TextUI variant="desc" className="mt-1">
              {ROLE_LABELS[user.role] ?? user.role}
            </TextUI>
          </div>

          <div>
            <TextUI variant="label">Версия модели</TextUI>
            <TextUI variant="desc" className="mt-1">
              {user.model_version}
            </TextUI>
          </div>

          <div>
            <TextUI variant="label">Навыки</TextUI>
            <TextUI variant="desc" className="mt-1">
              {skills.map(([name, level]) => `${name} (${level})`).join(", ") ||
                "Не указаны"}
            </TextUI>
          </div>
        </div>
      ) : null}
    </ModalUI>
  );
};

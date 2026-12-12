import type { UserResponse } from "@/shared/api/users";
import { SkillsChips } from "@/shared/components/SkillsChips";
import { ModalUI } from "@/shared/components/UI/ModalUI";
import { TextUI } from "@/shared/components/UI/TextUI";

const ROLE_LABELS: Record<string, string> = {
  admin: "Администратор",
  teacher: "Преподаватель",
};

export const TeacherDetailsModal = ({
  user,
  isLoading,
  hasError,
  onClose,
}: {
  user: UserResponse | null;
  isLoading: boolean;
  hasError: boolean;
  onClose: () => void;
}) => {
  return (
    <ModalUI
      title={user ? user.fullname : "Пользователь"}
      subtitle={user ? `ID: ${user.id}` : undefined}
      onClose={onClose}
      className="max-w-2xl"
    >
      {isLoading ? (
        <TextUI variant="desc">Загрузка...</TextUI>
      ) : hasError ? (
        <TextUI variant="error">
          Не удалось загрузить данные пользователя
        </TextUI>
      ) : user ? (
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
            <div className="mt-1">
              <SkillsChips skillsSet={user.skills_set} />
            </div>
          </div>
        </div>
      ) : null}
    </ModalUI>
  );
};

import type { UserResponse } from "@/shared/api/users";
import { skillsSetToLevels } from "@/shared/utils/skillsSet";
import { ButtonUI } from "./UI/ButtonUI";
import { TextUI } from "./UI/TextUI";

const ROLE_LABELS: Record<string, string> = {
  admin: "Администратор",
  teacher: "Преподаватель",
};

export const TeacherCard = ({
  user,
  isAdmin,
  isFirstAdmin,
  isSaving,
  onEdit,
  onDelete,
}: {
  user: UserResponse;
  isAdmin: boolean;
  isFirstAdmin: boolean;
  isSaving: boolean;
  onEdit: (user: UserResponse) => void;
  onDelete: (user: UserResponse) => void;
}) => {
  return (
    <div className="bg-white border border-gray-300 p-4">
      <TextUI variant="normal" title={user.fullname}>
        <span className="line-clamp-1">{user.fullname}</span>
      </TextUI>

      <TextUI variant="desc" className="mt-1">
        {user.email}
      </TextUI>

      <TextUI variant="desc" className="mt-1">
        {ROLE_LABELS[user.role] ?? user.role}
      </TextUI>

      <TextUI variant="desc" className="mt-1 line-clamp-2">
        Навыки:{" "}
        {Object.entries(skillsSetToLevels(user.skills_set))
          .map(([name, level]) => `${name} (${level})`)
          .join(", ") || "не указаны"}
      </TextUI>

      {isAdmin && (
        <div className="flex justify-between gap-2 mt-2">
          <ButtonUI variant="link" onClick={() => onEdit(user)}>
            Изменить
          </ButtonUI>

          {!isFirstAdmin && (
            <ButtonUI
              variant="link"
              onClick={() => onDelete(user)}
              disabled={isSaving}
            >
              Удалить
            </ButtonUI>
          )}
        </div>
      )}
    </div>
  );
};

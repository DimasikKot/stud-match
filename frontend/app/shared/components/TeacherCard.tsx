import type { UserResponse } from "@/shared/api/users";
import { skillsSetToLevels } from "@/shared/utils/skillsSet";
import { ButtonUI } from "./UI/ButtonUI";
import { IconUI } from "./UI/IconUI";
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
  onClick,
  onEdit,
  onDelete,
}: {
  user: UserResponse;
  isAdmin: boolean;
  isFirstAdmin: boolean;
  isSaving: boolean;
  onClick: () => void;
  onEdit: (user: UserResponse) => void;
  onDelete: (user: UserResponse) => void;
}) => {
  return (
    <div
      onClick={onClick}
      className="bg-white border border-gray-300 p-4 cursor-pointer
        transition-all duration-200 hover:border-gray-400 hover:shadow-md"
    >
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

      <div className="flex justify-between gap-2 mt-2">
        {isAdmin && (
          <>
            <ButtonUI
              variant="icon"
              tooltip="Изменить"
              onClick={() => onEdit(user)}
            >
              <IconUI name="edit" />
            </ButtonUI>

            {!isFirstAdmin && (
              <ButtonUI
                variant="icon"
                tooltip="Удалить"
                onClick={() => onDelete(user)}
                disabled={isSaving}
                className="text-red-600 hover:text-red-800"
              >
                <IconUI name="delete" />
              </ButtonUI>
            )}
          </>
        )}
      </div>
    </div>
  );
};

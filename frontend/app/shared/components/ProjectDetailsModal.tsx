import type { ProjectDetailResponse } from "@/shared/api/projects";
import { skillsSetToLevels } from "@/shared/utils/skillsSet";
import { ModalUI } from "@/shared/components/UI/ModalUI";
import { TextUI } from "@/shared/components/UI/TextUI";

export const ProjectDetailsModal = ({
  project,
  isLoading,
  hasError,
  onClose,
}: {
  project: ProjectDetailResponse | null;
  isLoading: boolean;
  hasError: boolean;
  onClose: () => void;
}) => {
  const constraints = project?.constraints_set ?? {};
  const minStudents =
    typeof constraints.min_students === "number"
      ? constraints.min_students
      : null;
  const maxStudents =
    typeof constraints.max_students === "number"
      ? constraints.max_students
      : null;
  const skills = project
    ? Object.entries(skillsSetToLevels(project.skills_set))
    : [];

  return (
    <ModalUI
      title={project ? project.name : "Проект"}
      subtitle={
        project
          ? `ID: ${project.id} · Обновлён: ${new Date(project.updated_at).toLocaleDateString("ru-RU")}`
          : undefined
      }
      onClose={onClose}
      className="max-w-2xl"
    >
      {isLoading ? (
        <TextUI variant="desc">Загрузка...</TextUI>
      ) : hasError ? (
        <TextUI variant="error">Не удалось загрузить данные проекта</TextUI>
      ) : project ? (
        <div className="flex flex-col gap-4">
          <div>
            <TextUI variant="label">Описание</TextUI>
            <TextUI variant="desc" className="mt-1 whitespace-pre-wrap">
              {project.description || "Описание отсутствует"}
            </TextUI>
          </div>

          <div>
            <TextUI variant="label">Ограничения по студентам</TextUI>
            <TextUI variant="desc" className="mt-1">
              {minStudents !== null || maxStudents !== null
                ? `${minStudents ?? "..."} - ${maxStudents ?? "..."}`
                : "Не заданы"}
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

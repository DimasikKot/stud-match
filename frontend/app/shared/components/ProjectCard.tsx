import type { ProjectResponse } from "@/shared/api/projects";
import { skillsSetToLevels } from "@/shared/utils/skillsSet";
import { ButtonUI } from "./UI/ButtonUI";
import { IconUI } from "./UI/IconUI";
import { TextUI } from "./UI/TextUI";

export const ProjectCard = ({
  project,
  onClick,
  onEdit,
  onDelete,
}: {
  project: ProjectResponse;
  onClick: () => void;
  onEdit: (project: ProjectResponse) => void;
  onDelete: (projectId: number) => void;
}) => {
  const skills = Object.entries(skillsSetToLevels(project.skills_set));

  return (
    <div
      onClick={onClick}
      className="bg-white border border-gray-300 p-4 cursor-pointer
        transition-all duration-200 hover:border-gray-400 hover:shadow-md"
    >
      <TextUI variant="normal" title={project.name}>
        <span className="line-clamp-1">{project.name}</span>
      </TextUI>

      <TextUI variant="desc" className="mt-1 line-clamp-3">
        {project.description}
      </TextUI>

      <TextUI variant="desc" className="mt-1 line-clamp-2">
        Навыки:{" "}
        {skills.map(([name, level]) => `${name} (${level})`).join(", ") ||
          "не указаны"}
      </TextUI>

      <TextUI variant="desc" className="mt-1">
        Обновлён: {new Date(project.updated_at).toLocaleDateString("ru-RU")}
      </TextUI>

      <div className="flex gap-1 justify-between mt-2">
        <ButtonUI
          variant="icon"
          tooltip="Изменить"
          onClick={() => onEdit(project)}
        >
          <IconUI name="edit" />
        </ButtonUI>

        <ButtonUI
          variant="icon"
          tooltip="Удалить"
          onClick={() => onDelete(project.id)}
          className="text-red-600 hover:text-red-800"
        >
          <IconUI name="delete" />
        </ButtonUI>
      </div>
    </div>
  );
};

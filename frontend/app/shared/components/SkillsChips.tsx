import type { ReactNode } from "react";

import { formatSkillValue, skillsSetToLevels } from "@/shared/utils/skillsSet";
import { TextUI } from "./UI/TextUI";

export const SkillsChips = ({
  skillsSet,
  emptyText = "Не указаны",
}: {
  skillsSet?: Record<string, unknown> | null;
  emptyText?: ReactNode;
}) => {
  const skills = Object.entries(skillsSetToLevels(skillsSet));

  if (skills.length === 0) {
    return <TextUI variant="desc">{emptyText}</TextUI>;
  }

  return (
    <div className="flex flex-col gap-1 max-h-64 overflow-y-auto pr-1">
      {skills.map(([name, level]) => (
        <span
          key={name}
          title={`${name}: ${formatSkillValue(level)}`}
          className="w-fit border border-gray-200 bg-gray-100 px-1 py-0.5 text-xs text-gray-700"
        >
          {name}: {formatSkillValue(level)}
        </span>
      ))}
    </div>
  );
};

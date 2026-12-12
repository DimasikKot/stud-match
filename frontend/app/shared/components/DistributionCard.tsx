import {
  DISTRIBUTION_STATUS_CLASSES,
  DISTRIBUTION_STATUS_LABELS,
  type DistributionListItem,
} from "@/shared/api/distributions";
import { ButtonUI } from "./UI/ButtonUI";
import { IconUI } from "./UI/IconUI";
import { TextUI } from "./UI/TextUI";

export const DistributionCard = ({
  distribution,
  isRunning,
  onEdit,
  onView,
  onDelete,
  onRun,
  onCopy,
}: {
  distribution: DistributionListItem;
  isRunning: boolean;
  onEdit: (distribution: DistributionListItem) => void;
  onView: (distribution: DistributionListItem) => void;
  onDelete: (distribution: DistributionListItem) => void;
  onRun: (distribution: DistributionListItem) => void;
  onCopy: (distribution: DistributionListItem) => void;
}) => {
  return (
    <div
      onClick={() => onView(distribution)}
      className="bg-white border border-gray-300 p-4 cursor-pointer
        transition-all duration-200 hover:border-gray-400 hover:shadow-md"
    >
      <div className="flex items-start justify-between gap-3">
        <TextUI variant="normal" title={distribution.name}>
          <span className="line-clamp-2">{distribution.name}</span>
        </TextUI>
        <TextUI
          variant="label"
          className={DISTRIBUTION_STATUS_CLASSES[distribution.status]}
        >
          {DISTRIBUTION_STATUS_LABELS[distribution.status]}
        </TextUI>
      </div>

      <TextUI variant="desc" className="mt-2">
        Студентов: {distribution.student_count}, проектов:{" "}
        {distribution.project_count}, преподавателей:{" "}
        {distribution.teacher_count}
      </TextUI>

      <TextUI variant="desc" className="mt-1">
        Обновлено:{" "}
        {new Date(distribution.updated_at).toLocaleDateString("ru-RU")}
      </TextUI>

      <div className="flex items-center justify-between gap-2 mt-3">
        <div className="flex gap-1">
          <ButtonUI
            variant="icon"
            tooltip="Создать копию"
            onClick={() => onCopy(distribution)}
          >
            <IconUI name="content_copy" />
          </ButtonUI>

          {distribution.status === "not_started" && (
            <ButtonUI
              variant="icon"
              tooltip="Изменить"
              onClick={() => onEdit(distribution)}
            >
              <IconUI name="edit" />
            </ButtonUI>
          )}
        </div>

        {distribution.status === "not_started" && (
          <ButtonUI onClick={() => onRun(distribution)} disabled={isRunning}>
            {isRunning ? "Отправка..." : "Запустить"}
          </ButtonUI>
        )}

        {distribution.status === "not_started" && (
          <div className="shrink-0" style={{ width: 20, height: 24 }} />
        )}

        <ButtonUI
          variant="icon"
          tooltip="Удалить"
          onClick={() => onDelete(distribution)}
          className="text-red-600 hover:text-red-800"
        >
          <IconUI name="delete" />
        </ButtonUI>
      </div>
    </div>
  );
};

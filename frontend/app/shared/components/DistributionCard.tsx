import type {
  DistributionListItem,
  DistributionStatusValue,
} from "@/shared/api/distributions";
import { ButtonUI } from "./UI/ButtonUI";
import { IconUI } from "./UI/IconUI";
import { TextUI } from "./UI/TextUI";

const STATUS_LABELS: Record<DistributionStatusValue, string> = {
  not_started: "Не начато",
  queued: "В очереди",
  distributing: "Распределяется",
  distributed: "Распределено",
  failed: "Ошибка",
};

const STATUS_CLASSES: Record<DistributionStatusValue, string> = {
  not_started: "text-gray-600",
  queued: "text-blue-700",
  distributing: "text-amber-600",
  distributed: "text-green-700",
  failed: "text-red-600",
};

export const DistributionCard = ({
  distribution,
  isRunning,
  onEdit,
  onView,
  onDelete,
  onRun,
}: {
  distribution: DistributionListItem;
  isRunning: boolean;
  onEdit: (distribution: DistributionListItem) => void;
  onView: (distribution: DistributionListItem) => void;
  onDelete: (distribution: DistributionListItem) => void;
  onRun: (distribution: DistributionListItem) => void;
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
        <TextUI variant="label" className={STATUS_CLASSES[distribution.status]}>
          {STATUS_LABELS[distribution.status]}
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

      <div className="flex flex-wrap gap-1 mt-3">
        <div className="flex justify-between gap-2 w-full">
          <ButtonUI
            variant="icon"
            tooltip="Изменить"
            onClick={() => onEdit(distribution)}
          >
            <IconUI name="edit" />
          </ButtonUI>

          <ButtonUI
            variant="icon"
            tooltip="Удалить"
            onClick={() => onDelete(distribution)}
            className="text-red-600 hover:text-red-800"
          >
            <IconUI name="delete" />
          </ButtonUI>
        </div>

        <ButtonUI
          onClick={() => onRun(distribution)}
          disabled={
            isRunning ||
            distribution.status === "queued" ||
            distribution.status === "distributing"
          }
          className="ml-auto"
        >
          {isRunning ? "Отправка..." : "Запустить"}
        </ButtonUI>
      </div>
    </div>
  );
};

import type {
  DistributionResponse,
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

function hasResult(result: DistributionResponse["result_set"]): boolean {
  if (Array.isArray(result)) {
    return result.length > 0;
  }
  return Object.keys(result).length > 0;
}

function formatResult(result: DistributionResponse["result_set"]): string {
  if (Array.isArray(result)) {
    const projects = result.reduce<number>((sum, item) => {
      const nested = (item as { projects?: unknown[] }).projects;
      return sum + (Array.isArray(nested) ? nested.length : 0);
    }, 0);
    return `Проектов в результате: ${projects}`;
  }
  return `Записей: ${Object.keys(result).length}`;
}

export const DistributionCard = ({
  distribution,
  isRunning,
  onEdit,
  onView,
  onDelete,
  onRun,
}: {
  distribution: DistributionResponse;
  isRunning: boolean;
  onEdit: (distribution: DistributionResponse) => void;
  onView: (distribution: DistributionResponse) => void;
  onDelete: (distribution: DistributionResponse) => void;
  onRun: (distribution: DistributionResponse) => void;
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
        Студентов: {distribution.selected_student_ids.length}, проектов:{" "}
        {distribution.selected_project_ids.length}, преподавателей:{" "}
        {distribution.selected_teacher_ids.length}
      </TextUI>

      <TextUI variant="desc" className="mt-1">
        Обновлено:{" "}
        {new Date(distribution.updated_at).toLocaleDateString("ru-RU")}
      </TextUI>

      {hasResult(distribution.result_set) && (
        <TextUI variant="desc" className="mt-2 line-clamp-3">
          Результат: {formatResult(distribution.result_set)}
        </TextUI>
      )}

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

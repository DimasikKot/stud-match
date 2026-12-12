import toast from "react-hot-toast";

import { TextUI } from "@/shared/components/UI/TextUI";
import { ButtonUI } from "@/shared/components/UI/ButtonUI";
import { IconUI } from "@/shared/components/UI/IconUI";
import { TooltipUI } from "@/shared/components/UI/TooltipUI";
import {
  fetchRustfsObjectFeatures,
  type RustfsObjectResponse,
} from "@/shared/api/rustfsObjects";
import { formatSize } from "@/shared/utils/size";
import { fileTypeColor } from "@/shared/utils/fileTypeColor";
import { isViewableFile } from "@/shared/utils/isViewableFile";

export const RustfsObjectCard = ({
  file,
  onClick,
  onDownloadClick = () => toast.error("Обработка скачивания не настроена"),
  onDeleteClick = () => toast.error("Обработка удаления не настроена"),
  className: customClassName,
}: {
  file: RustfsObjectResponse;
  onClick?: () => void;
  onDownloadClick?: React.MouseEventHandler<HTMLButtonElement>;
  onDeleteClick?: React.MouseEventHandler<HTMLButtonElement>;
  className?: string;
}) => {
  const studentNames = file.student_fullnames ?? [];
  const canView = isViewableFile(file.filename);

  const className = `
        flex flex-col justify-between pb-2 px-1 gap-1
        transition-all duration-200 border
        ${canView ? "cursor-pointer" : "cursor-default"}
        ${fileTypeColor(file.filename)}
        ${customClassName}
      `;

  return (
    <div onClick={canView ? onClick : undefined} className={className}>
      <div className="flex-1 h-full">
        <div className="flex flex-row justify-between gap-4">
          <div className="flex flex-1 min-w-0 max-h-12 flex-row items-center gap-2">
            <TextUI
              variant="subtitleL"
              title={file.filename}
              className="mt-1 line-clamp-1"
            >
              {file.filename}
            </TextUI>

            {/* <TextUI variant="desc" className="flex items-end mt-0.5 h-min shrink-0">
              (id: {file.id})
            </TextUI> */}
          </div>

          {!file.model_version && (
            <>
              <ButtonUI
                onClick={onDownloadClick}
                variant="icon"
                tooltip={formatSize(file.size)}
                className="flex-max -mx-2 my-1 text-left"
              >
                <IconUI name="download" />
              </ButtonUI>

              <ButtonUI
                onClick={onDeleteClick}
                variant="icon"
                className="flex-max -mx-2 my-1 text-right text-red-600 hover:text-red-800"
              >
                <IconUI name="delete" />
              </ButtonUI>
            </>
          )}

          <IconUI
            name={file.status === "not_extracted" ? "help_outline" : "sell"}
            title={file.status + " " + file.id + " " + file.updated_at}
            className={
              file.status === "extracted"
                ? "text-green-500"
                : file.status === "failed"
                  ? "text-red-500"
                  : file.status === "queued"
                    ? "text-yellow-500"
                    : file.status === "extracting"
                      ? "text-yellow-600"
                      : file.status === "skipped"
                        ? "text-blue-500"
                        : "text-gray-500"
            }
          />
        </div>
      </div>

      {studentNames.length > 0 && (
        <TextUI
          variant="desc"
          title={studentNames.join(", ")}
          className="line-clamp-2"
        >
          Студенты: {studentNames.join(", ")}
        </TextUI>
      )}

      <TooltipUI
        loader={async () => {
          const features = await fetchRustfsObjectFeatures(file.id);
          return features.feature_set &&
            Object.keys(features.feature_set).length > 0
            ? features.feature_set
            : null;
        }}
        placement="bottom"
        isJSON
      >
        <div className="flex items-center gap-1 text-gray-500">
          <IconUI size="16px" name="analytics" />
          <TextUI variant="desc">
            {file.status === "extracted" ? "Признаки" : "Информация"}
          </TextUI>
        </div>
      </TooltipUI>

      {file.model_version && (
        <>
          <div className="w-full flex-1 border-b border-gray-300" />

          <div className="flex justify-between -mb-1 gap-3 items-end">
            <ButtonUI
              onClick={onDownloadClick}
              variant="icon"
              tooltip={formatSize(file.size)}
              className="flex-max text-left"
            >
              <IconUI name="download" />
            </ButtonUI>

            <TextUI
              variant="desc"
              title={file.model_version}
              className="flex flex-1 text-center justify-center items-center line-clamp-1"
            >
              {file.model_version}
            </TextUI>

            <div>
              <ButtonUI
                onClick={onDeleteClick}
                variant="icon"
                tooltip="Удалить файл"
                className="flex-max text-right text-red-600 hover:text-red-800"
              >
                <IconUI name="delete" />
              </ButtonUI>
            </div>
          </div>
        </>
      )}
    </div>
  );
};

import toast from "react-hot-toast";

import { TextUI } from "@/shared/components/UI/TextUI";
import { ButtonUI } from "./UI/ButtonUI";
import { IconUI } from "./UI/IconUI";
import { TooltipUI } from "./UI/TooltipUI";

export interface RustfsObjectCardFile {
  id: number;
  name: string;
  status: string;
  student_fullname: string | null;
  feature_set?: Record<string, unknown>;
}

export const RustfsObjectCard = ({
  file,
  onClick,
  onDownloadClick = () => toast.error("Обработка скачивания не настроена"),
  onDeleteClick = () => toast.error("Обработка удаления не настроена"),
  className: customClassName,
}: {
  file: RustfsObjectCardFile;
  onClick?: () => void;
  onDownloadClick?: React.MouseEventHandler<HTMLButtonElement>;
  onDeleteClick?: React.MouseEventHandler<HTMLButtonElement>;
  className?: string;
}) => {
  const featuresText = file.feature_set ? JSON.stringify(file.feature_set) : "";

  const className = `
        flex flex-col justify-between pb-2 px-1 gap-1
        transition-all duration-200 cursor-pointer 
        bg-white border border-gray-300
        ${customClassName}
      `;

  return (
    <div onClick={onClick} className={className}>
      <div className="flex-1 h-full">
        <div className="flex flex-row justify-between gap-4">
          <div className="flex flex-1 min-w-0 max-h-12 flex-row items-center gap-2">
            <TextUI
              variant="subtitleL"
              title={file.name}
              className="mt-1 line-clamp-1"
            >
              {file.name}
            </TextUI>

            {/* <TextUI variant="desc" className="flex items-end mt-0.5 h-min shrink-0">
              (id: {file.id})
            </TextUI> */}
          </div>

          {!file.student_fullname && (
            <>
              <ButtonUI
                onClick={onDownloadClick}
                variant="icon"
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
            title={file.status}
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

      {featuresText && featuresText !== "{}" && (
        <TooltipUI content={featuresText} placement="bottom" isJSON>
          <TextUI variant="desc" className="line-clamp-2 break-all">
            {featuresText}
          </TextUI>
        </TooltipUI>
      )}

      {file.student_fullname && (
        <>
          <div className="w-full flex-1 border-b border-gray-300" />

          <div className="flex justify-between -mb-1 gap-3 items-end">
            <ButtonUI
              onClick={onDownloadClick}
              variant="icon"
              className="flex-max text-left"
            >
              <div className="select-none material-icons">download</div>
            </ButtonUI>

            <TextUI
              variant="desc"
              title={file.student_fullname}
              className="flex flex-1 text-center justify-center items-center line-clamp-1"
            >
              {file.student_fullname}
            </TextUI>

            <div>
              <ButtonUI
                onClick={onDeleteClick}
                variant="icon"
                className="flex-max text-right text-red-600 hover:text-red-800"
              >
                <div className="select-none material-icons">delete</div>
              </ButtonUI>
            </div>
          </div>
        </>
      )}
    </div>
  );
};

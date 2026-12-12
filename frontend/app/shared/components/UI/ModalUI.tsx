import type { ReactNode } from "react";

import { ButtonUI } from "./ButtonUI";
import { IconUI } from "./IconUI";
import { TextUI } from "./TextUI";

export const ModalUI = ({
  title,
  subtitle,
  onClose,
  className,
  children,
}: {
  title: ReactNode;
  subtitle?: ReactNode;
  onClose: () => void;
  className?: string;
  children: ReactNode;
}) => {
  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 p-4"
      onClick={onClose}
    >
      <div
        className={`bg-white border border-gray-300 w-full max-w-3xl max-h-[85vh]
          flex flex-col overflow-hidden ${className ?? ""}`}
        onClick={(event) => event.stopPropagation()}
      >
        <div className="flex items-center justify-between gap-4 px-6 py-4 border-b border-gray-300">
          <div className="min-w-0">
            <TextUI variant="title" className="line-clamp-1">
              {title}
            </TextUI>
            {subtitle && (
              <TextUI variant="desc" className="mt-1">
                {subtitle}
              </TextUI>
            )}
          </div>

          <ButtonUI variant="icon" onClick={onClose} title="Закрыть">
            <IconUI size="24px" name="close" />
          </ButtonUI>
        </div>

        <div className="flex-1 overflow-y-auto px-6 py-4">{children}</div>
      </div>
    </div>
  );
};

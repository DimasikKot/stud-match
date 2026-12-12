import { IconUI } from "./IconUI";
import { TextUI } from "./TextUI";

export const CheckboxUI = ({
  value,
  onClick,
  tooltip,
  title,
  color = "text-blue-600",
  className: customClassName,
}: {
  value: boolean;
  onClick: () => void;
  title?: string;
  tooltip?: string;
  color?: string;
  className?: string;
}) => {
  const className = `
    flex items-center w-max cursor-pointer gap-2 p-1 ${title && "pr-2"}  hover:bg-gray-200/70 rounded-full transition-colors ${customClassName}
  `;

  return (
    <button
      type="button"
      onClick={onClick}
      className={className}
      title={tooltip}
    >
      <IconUI
        name={value ? "check_box" : "check_box_outline_blank"}
        color={value ? color : "text-gray-400"}
      />

      {title && <TextUI variant="label">{title}</TextUI>}
    </button>
  );
};

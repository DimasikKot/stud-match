import { useEffect, useLayoutEffect, useRef, useState } from "react";
import { createPortal } from "react-dom";

import { TextUI } from "@/shared/components/UI/TextUI";

const formatPrimitive = (value: unknown): string => {
  if (value === null) return "null";
  if (value === undefined) return "-";
  if (Array.isArray(value)) return JSON.stringify(value);
  return String(value);
};

const isPrimitiveList = (value: unknown[]): boolean =>
  value.every((item) => item === null || typeof item !== "object");

const formatMetrics = (
  spaces: number,
  metrics?: Record<string, unknown> | null,
): string => {
  if (!metrics || typeof metrics !== "object") return "";

  const lines: string[] = [];

  const walk = (value: unknown, depth: number) => {
    const pad = "  ".repeat(depth);

    if (Array.isArray(value)) {
      value.forEach((item, index) => {
        if (item && typeof item === "object") {
          lines.push(`${pad}[${index}]:`);
          walk(item, depth + spaces - 1);
        } else {
          lines.push(`${pad}[${index}]: ${formatPrimitive(item)}`);
        }
      });
      return;
    }

    for (const [key, item] of Object.entries(
      value as Record<string, unknown>,
    )) {
      const isComplexObject =
        item &&
        typeof item === "object" &&
        !(Array.isArray(item) && isPrimitiveList(item));
      if (isComplexObject) {
        lines.push(`${pad}${key}:`);
        walk(item, depth + spaces - 1);
      } else {
        lines.push(`${pad}${key}: ${formatPrimitive(item)}`);
      }
    }
  };

  walk(metrics, 0);
  return lines.join("\n");
};

export const TooltipUI = ({
  content,
  loader,
  children,
  className: customClassName,
  isJSON = false,
  JSONSpaces = 2,
  placement = "right",
}: {
  content?: string | Record<string, unknown>;
  loader?: () => Promise<Record<string, unknown> | null | undefined>;
  children: React.ReactNode;
  className?: string;
  isJSON?: boolean;
  JSONSpaces?: number;
  placement?: "right" | "top" | "bottom";
}) => {
  const [visible, setVisible] = useState(false);
  const [loadedContent, setLoadedContent] = useState<
    Record<string, unknown> | null | undefined
  >(undefined);
  const [isLoadingContent, setIsLoadingContent] = useState(false);
  const requestedRef = useRef(false);
  const [position, setPosition] = useState<{
    left: number;
    top: number;
    translateY: string;
  } | null>(null);
  const timerRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const wrapperRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    return () => {
      if (timerRef.current) clearTimeout(timerRef.current);
    };
  }, []);

  useLayoutEffect(() => {
    if (!visible || !wrapperRef.current) {
      setPosition(null);
      return;
    }
    const rect = wrapperRef.current.getBoundingClientRect();
    setPosition(
      {
        right: {
          left: rect.right + window.scrollX,
          top: rect.bottom + window.scrollY,
          translateY: "-100%",
        },
        top: {
          left: rect.left + window.scrollX,
          top: rect.top + window.scrollY,
          translateY: "-100%",
        },
        bottom: {
          left: rect.left + window.scrollX,
          top: rect.bottom + window.scrollY,
          translateY: "0",
        },
      }[placement],
    );
  }, [visible, placement]);

  useEffect(() => {
    if (!visible || !loader || requestedRef.current) return;
    requestedRef.current = true;
    setIsLoadingContent(true);
    loader()
      .then(setLoadedContent)
      .catch(() => setLoadedContent(null))
      .finally(() => setIsLoadingContent(false));
  }, [visible, loader]);

  const effectiveContent = content ?? loadedContent;
  const hasContent =
    !!effectiveContent &&
    (typeof effectiveContent !== "object" ||
      Object.keys(effectiveContent).length > 0);

  const handleMouseEnter = () => {
    timerRef.current = setTimeout(() => setVisible(true), 1000);
  };

  const handleMouseLeave = () => {
    if (timerRef.current) {
      clearTimeout(timerRef.current);
      timerRef.current = null;
    }
    setVisible(false);
  };

  return (
    <div
      ref={wrapperRef}
      className={`relative ${customClassName ?? ""}`}
      onMouseEnter={handleMouseEnter}
      onMouseLeave={handleMouseLeave}
    >
      {children}

      {visible &&
        (hasContent || isLoadingContent) &&
        position &&
        createPortal(
          <div
            className="absolute z-9999 max-h-80 max-w-120 w-max rounded-md overflow-y-auto bg-gray-900/80 px-3 py-2 border border-gray-300"
            style={{
              left: position.left,
              top: position.top,
              transform: `translateY(${position.translateY})`,
            }}
          >
            <TextUI
              variant="label"
              isSelectable
              className="text-white whitespace-pre-wrap"
            >
              {isLoadingContent
                ? "Загрузка..."
                : isJSON && typeof effectiveContent !== "string"
                  ? formatMetrics(JSONSpaces, effectiveContent)
                  : String(effectiveContent)}
            </TextUI>
          </div>,
          document.body,
        )}
    </div>
  );
};

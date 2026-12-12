import { useMemo, useRef, useState } from "react";

import { fetchSkills, type SkillResponse } from "@/shared/api/skills";
import { IconUI } from "@/shared/components/UI/IconUI";
import { InputUI } from "@/shared/components/UI/InputUI";
import { TextUI } from "@/shared/components/UI/TextUI";

const clampLevel = (level: number): number =>
  Math.min(1, Math.max(0, Math.round(level * 100) / 100));

export const SkillsPicker = ({
  value,
  onChange,
  placeholder = "Начните вводить название навыка",
}: {
  value: Record<string, number>;
  onChange: (levels: Record<string, number>) => void;
  placeholder?: string;
}) => {
  const [query, setQuery] = useState("");
  const [isOpen, setIsOpen] = useState(false);
  const [skills, setSkills] = useState<SkillResponse[]>([]);
  const [isSkillsLoading, setIsSkillsLoading] = useState(false);
  const [dropUp, setDropUp] = useState(false);
  const skillsRequestedRef = useRef(false);
  const blurTimeout = useRef<ReturnType<typeof setTimeout> | null>(null);
  const wrapperRef = useRef<HTMLDivElement>(null);

  const ensureSkills = () => {
    if (skillsRequestedRef.current) return;
    skillsRequestedRef.current = true;
    setIsSkillsLoading(true);
    fetchSkills()
      .then((response) => setSkills(response.data))
      .catch(() => setSkills([]))
      .finally(() => setIsSkillsLoading(false));
  };

  const suggestions = useMemo(() => {
    const normalized = query.trim().toLowerCase();
    return skills
      .filter((skill) => !(skill.name in value))
      .filter((skill) =>
        normalized ? skill.name.toLowerCase().includes(normalized) : true,
      )
      .slice(0, 8);
  }, [skills, value, query]);

  const addSkill = (name: string) => {
    if (!(name in value)) {
      onChange({ ...value, [name]: 1 });
    }
    setQuery("");
    setIsOpen(false);
  };

  const setLevel = (name: string, position: number) => {
    onChange({ ...value, [name]: clampLevel(position / 100) });
  };

  const removeSkill = (name: string) => {
    const next = { ...value };
    delete next[name];
    onChange(next);
  };

  const openPicker = () => {
    const rect = wrapperRef.current?.getBoundingClientRect();
    if (rect) {
      setDropUp(window.innerHeight - rect.bottom < 260);
    }
    setIsOpen(true);
  };

  return (
    <div className="relative" ref={wrapperRef}>
      <div
        onFocus={() => {
          ensureSkills();
          openPicker();
        }}
        onBlur={() => {
          blurTimeout.current = setTimeout(() => setIsOpen(false), 150);
        }}
      >
        <InputUI
          value={query}
          onChange={(event) => {
            ensureSkills();
            setQuery(event.target.value);
            openPicker();
          }}
          placeholder={placeholder}
          onEnter={() => {
            if (suggestions.length === 1) {
              addSkill(suggestions[0].name);
            }
          }}
        />
      </div>

      {isOpen && (suggestions.length > 0 || isSkillsLoading) && (
        <div
          className={`absolute z-20 w-full border border-gray-300 bg-white shadow-lg
            max-h-48 overflow-y-auto ${dropUp ? "bottom-full mb-1" : "top-full mt-1"}`}
        >
          {isSkillsLoading && suggestions.length === 0 && (
            <div className="px-3 py-1.5">
              <TextUI variant="desc" span>
                Загрузка навыков...
              </TextUI>
            </div>
          )}
          {suggestions.map((skill) => (
            <button
              key={skill.id}
              type="button"
              className="w-full px-3 py-1.5 text-left hover:bg-gray-100"
              onMouseDown={(event) => {
                event.preventDefault();
                if (blurTimeout.current) clearTimeout(blurTimeout.current);
                addSkill(skill.name);
              }}
            >
              <TextUI variant="normal" span>
                {skill.name}
              </TextUI>
            </button>
          ))}
        </div>
      )}

      {Object.keys(value).length > 0 && (
        <div className="mt-2 flex flex-col gap-1">
          {Object.entries(value).map(([name, level]) => (
            <div
              key={name}
              className="flex items-center gap-2 border border-gray-300 px-2 py-1"
            >
              <TextUI variant="label" className="flex-1">
                {name}
              </TextUI>
              <input
                type="range"
                min={1}
                max={100}
                step={1}
                value={Math.round(clampLevel(level) * 100)}
                onChange={(event) =>
                  setLevel(name, Number.parseInt(event.target.value, 10))
                }
                className="w-48 cursor-pointer accent-blue-500"
                aria-label={`Уровень навыка ${name}`}
              />
              <TextUI variant="normal" className="w-12 text-right">
                {clampLevel(level).toFixed(2)}
              </TextUI>
              <IconUI
                name="close"
                size="16px"
                onClick={() => removeSkill(name)}
                className="cursor-pointer text-gray-500 hover:text-gray-800"
              />
            </div>
          ))}
        </div>
      )}
    </div>
  );
};

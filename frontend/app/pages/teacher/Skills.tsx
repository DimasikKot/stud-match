import { useEffect, useState } from "react";
import toast from "react-hot-toast";

import {
  createSkill,
  fetchSkills,
  syncSkills,
  type SkillResponse,
} from "@/shared/api/skills";
import { PageLayout } from "@/shared/components/Layouts/PageLayout";
import { ButtonUI } from "@/shared/components/UI/ButtonUI";
import { InputUI } from "@/shared/components/UI/InputUI";
import { TextUI } from "@/shared/components/UI/TextUI";

export default function Skills() {
  const [skills, setSkills] = useState<SkillResponse[]>([]);
  const [newSkillName, setNewSkillName] = useState("");
  const [isLoading, setIsLoading] = useState(true);
  const [hasError, setHasError] = useState(false);
  const [isSaving, setIsSaving] = useState(false);
  const [isSyncing, setIsSyncing] = useState(false);

  useEffect(() => {
    fetchSkills()
      .then((response) => setSkills(response.data))
      .catch(() => setHasError(true))
      .finally(() => setIsLoading(false));
  }, []);

  const handleAddSkill = async () => {
    const name = newSkillName.trim();
    if (!name) {
      toast.error("Введите название навыка");
      return;
    }

    setIsSaving(true);
    try {
      const created = await createSkill(name);
      setSkills((prev) =>
        [...prev, created].sort((a, b) => a.name.localeCompare(b.name)),
      );
      setNewSkillName("");
      toast.success("Навык добавлен");
    } catch {
      // Ошибка уже показана через errorValidate
    } finally {
      setIsSaving(false);
    }
  };

  const handleSyncSkills = async () => {
    if (!window.confirm("Удалить навыки, которых нет в профилях студентов?")) {
      return;
    }

    setIsSyncing(true);
    try {
      const result = await syncSkills();
      const response = await fetchSkills();
      setSkills(response.data);
      const normalized =
        result.students_normalized +
        result.teachers_normalized +
        result.projects_normalized;
      toast.success(
        [
          result.deleted_count > 0
            ? `Удалено навыков: ${result.deleted_count}`
            : "Все навыки актуальны",
          normalized > 0 ? `Нормализовано профилей: ${normalized}` : null,
        ]
          .filter(Boolean)
          .join(", "),
      );
    } catch {
      // Ошибка уже показана через errorValidate
    } finally {
      setIsSyncing(false);
    }
  };

  return (
    <PageLayout title="Навыки">
      <div className="bg-white border border-gray-300 p-4 mb-6">
        <div className="grid grid-cols-2 items-center justify-between mb-3 gap-2">
          <div className="flex flex-row justify-between">
            <TextUI variant="subtitle">Добавить навык</TextUI>

            <TextUI variant="desc" className="mt-2">
              Всего: {skills.length}
            </TextUI>
          </div>

          <ButtonUI
            variant="primary"
            onClick={handleSyncSkills}
            disabled={isSaving || isSyncing}
            className="w-fit"
          >
            {isSyncing
              ? "Синхронизация навыков..."
              : "Получить существующие навыки студентов"}
          </ButtonUI>
        </div>

        <div className="grid grid-cols-2 gap-2">
          <InputUI
            value={newSkillName}
            setValue={setNewSkillName}
            placeholder="Название навыка"
            onEnter={handleAddSkill}
            disabled={isSaving || isSyncing}
          />

          <ButtonUI
            onClick={handleAddSkill}
            disabled={isSaving || isSyncing}
            className="w-32 shrink-0"
          >
            {isSaving ? "Добавление..." : "Добавить"}
          </ButtonUI>
        </div>
      </div>

      {isLoading ? (
        <div className="bg-white border border-gray-300 text-center">
          <TextUI variant="desc">Загрузка...</TextUI>
        </div>
      ) : hasError ? (
        <div className="bg-white border border-gray-300 text-center">
          <TextUI variant="desc">Не удалось загрузить список навыков</TextUI>
        </div>
      ) : skills.length === 0 ? (
        <div className="bg-white border border-gray-300 text-center">
          <TextUI variant="desc">Навыков пока нет</TextUI>
        </div>
      ) : (
        <div className="bg-white border border-gray-300 p-4">
          <div className="flex flex-wrap gap-2">
            {skills.map((skill) => (
              <span
                key={skill.id}
                className="inline-flex items-center border border-gray-300 px-2 py-0.5"
              >
                <TextUI variant="label" span>
                  {skill.name}
                </TextUI>
              </span>
            ))}
          </div>
        </div>
      )}
    </PageLayout>
  );
}

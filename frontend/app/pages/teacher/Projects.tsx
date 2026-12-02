import { useEffect, useState } from "react";
import toast from "react-hot-toast";

import { fetchSkills, type SkillResponse } from "@/shared/api/skills";
import {
  createProject,
  deleteProject,
  fetchProject,
  fetchProjects,
  updateProject,
  type ProjectDetailResponse,
  type ProjectRequest,
  type ProjectResponse,
} from "@/shared/api/projects";
import { PageLayout } from "@/shared/components/Layouts/PageLayout";
import { ProjectCard } from "@/shared/components/ProjectCard";
import { ProjectFormCard } from "@/shared/components/ProjectFormCard";
import { ButtonUI } from "@/shared/components/UI/ButtonUI";
import { TextUI } from "@/shared/components/UI/TextUI";

export function Projects() {
  const [projects, setProjects] = useState<ProjectResponse[]>([]);
  const [skills, setSkills] = useState<SkillResponse[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [hasError, setHasError] = useState(false);

  const [showForm, setShowForm] = useState(false);
  const [editingProject, setEditingProject] =
    useState<ProjectDetailResponse | null>(null);
  const [isSaving, setIsSaving] = useState(false);

  useEffect(() => {
    Promise.all([
      fetchProjects()
        .then((response) => setProjects(response.data))
        .catch(() => setHasError(true)),
      fetchSkills()
        .then((response) => setSkills(response.data))
        .catch(() => setSkills([])),
    ]).finally(() => setIsLoading(false));
  }, []);

  const reloadProjects = () =>
    fetchProjects()
      .then((response) => setProjects(response.data))
      .catch(() => setHasError(true));

  const openCreateForm = () => {
    setEditingProject(null);
    setShowForm(true);
  };

  const openEditForm = async (project: ProjectResponse) => {
    try {
      const detail = await fetchProject(project.id);
      setEditingProject(detail);
      setShowForm(true);
    } catch {
      // Ошибка уже показана через errorValidate
    }
  };

  const handleSave = async (payload: ProjectRequest) => {
    setIsSaving(true);
    try {
      if (editingProject) {
        await updateProject(editingProject.id, payload);
        toast.success("Проект обновлён");
      } else {
        await createProject(payload);
        toast.success("Проект создан");
      }
      setEditingProject(null);
      setShowForm(false);
      await reloadProjects();
    } catch {
      // Ошибка уже показана через errorValidate
    } finally {
      setIsSaving(false);
    }
  };

  const handleDelete = async (projectId: number) => {
    try {
      await deleteProject(projectId);
      toast.success("Проект удалён");
      setProjects((prev) => prev.filter((project) => project.id !== projectId));
    } catch {
      // Ошибка уже показана через errorValidate
    }
  };

  return (
    <PageLayout title="Проекты">
      <div className="grid grid-cols-2 items-center justify-between mb-4">
        <TextUI variant="header">Проекты ({projects.length})</TextUI>

        <ButtonUI onClick={openCreateForm}>Создать проект</ButtonUI>
      </div>

      {showForm && (
        <ProjectFormCard
          key={editingProject?.id ?? "new"}
          project={editingProject}
          skills={skills}
          isSaving={isSaving}
          onSave={handleSave}
          onCancel={() => {
            setShowForm(false);
            setEditingProject(null);
          }}
        />
      )}

      {isLoading ? (
        <div className="bg-white border border-gray-300 text-center">
          <TextUI variant="desc">Загрузка...</TextUI>
        </div>
      ) : hasError ? (
        <div className="bg-white border border-gray-300 text-center">
          <TextUI variant="desc">Не удалось загрузить список проектов</TextUI>
        </div>
      ) : projects.length === 0 ? (
        <div className="bg-white border border-gray-300 text-center">
          <TextUI variant="desc">Проектов пока нет</TextUI>
        </div>
      ) : (
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
          {projects.map((project) => (
            <ProjectCard
              key={project.id}
              project={project}
              onEdit={openEditForm}
              onDelete={handleDelete}
            />
          ))}
        </div>
      )}
    </PageLayout>
  );
}

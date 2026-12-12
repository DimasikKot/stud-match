import { useEffect, useState } from "react";
import toast from "react-hot-toast";

import { fetchSkills, type SkillResponse } from "@/shared/api/skills";
import {
  deleteUser,
  fetchUsers,
  getCurrentUser,
  registerUser,
  updateUser,
  type UserResponse,
} from "@/shared/api/users";
import { PageLayout } from "@/shared/components/Layouts/PageLayout";
import { TeacherCard } from "@/shared/components/TeacherCard";
import { TeacherDetailsModal } from "@/shared/components/TeacherDetailsModal";
import {
  TeacherEditCard,
  type TeacherEditPayload,
} from "@/shared/components/TeacherEditCard";
import { ButtonUI } from "@/shared/components/UI/ButtonUI";
import { InputUI } from "@/shared/components/UI/InputUI";
import { ModalUI } from "@/shared/components/UI/ModalUI";
import { TextUI } from "@/shared/components/UI/TextUI";

const emptyTeacherForm = {
  fullname: "",
  email: "",
  password: "",
};

export default function Teachers() {
  const [users, setUsers] = useState<UserResponse[]>([]);
  const [skills, setSkills] = useState<SkillResponse[]>([]);
  const [isAdmin, setIsAdmin] = useState(false);
  const [isLoading, setIsLoading] = useState(true);
  const [hasError, setHasError] = useState(false);

  const [showCreateForm, setShowCreateForm] = useState(false);
  const [teacherForm, setTeacherForm] = useState(emptyTeacherForm);
  const [isSaving, setIsSaving] = useState(false);

  const [editingUser, setEditingUser] = useState<UserResponse | null>(null);
  const [viewingUser, setViewingUser] = useState<UserResponse | null>(null);

  const loadSkills = () =>
    fetchSkills()
      .then((response) => setSkills(response.data))
      .catch(() => setSkills([]));

  useEffect(() => {
    Promise.all([
      fetchUsers()
        .then((response) => setUsers(response.data))
        .catch(() => setHasError(true)),
      loadSkills(),
      getCurrentUser()
        .then((user) => setIsAdmin(user.role === "admin"))
        .catch(() => setIsAdmin(false)),
    ]).finally(() => setIsLoading(false));
  }, []);

  const handleCreateTeacher = async () => {
    if (!teacherForm.fullname || !teacherForm.email || !teacherForm.password) {
      toast.error("Заполните все поля");
      return;
    }

    setIsSaving(true);
    try {
      await registerUser({
        fullname: teacherForm.fullname,
        email: teacherForm.email,
        password: teacherForm.password,
      });
      toast.success("Преподаватель создан");
      setTeacherForm(emptyTeacherForm);
      setShowCreateForm(false);
      const response = await fetchUsers();
      setUsers(response.data);
    } catch {
      // Ошибка уже показана через errorValidate
    } finally {
      setIsSaving(false);
    }
  };

  const startEdit = (user: UserResponse) => {
    setEditingUser(user);
  };

  const firstAdminId = users.find((user) => user.role === "admin")?.id;

  const handleDeleteUser = async (user: UserResponse) => {
    if (!window.confirm(`Удалить пользователя ${user.fullname}?`)) return;

    setIsSaving(true);
    try {
      await deleteUser(user.id);
      setUsers((prev) => prev.filter((item) => item.id !== user.id));
      toast.success("Пользователь удалён");
    } catch {
      // Ошибка уже показана через errorValidate
    } finally {
      setIsSaving(false);
    }
  };

  const handleSaveEdit = async (payload: TeacherEditPayload) => {
    if (!editingUser) return;
    if (!payload.fullname || !payload.email) {
      toast.error("Заполните все поля");
      return;
    }

    setIsSaving(true);
    try {
      const updated = await updateUser(editingUser.id, payload);
      setUsers((prev) =>
        prev.map((user) => (user.id === updated.id ? updated : user)),
      );
      toast.success("Профиль обновлён");
      setEditingUser(null);
    } catch {
      // Ошибка уже показана через errorValidate
    } finally {
      setIsSaving(false);
    }
  };

  return (
    <PageLayout title="Преподаватели">
      <div className="grid grid-cols-2 items-center justify-between mb-4">
        <TextUI variant="header">Преподаватели ({users.length})</TextUI>

        {isAdmin && (
          <ButtonUI
            variant="secondary"
            onClick={() => setShowCreateForm(true)}
            className="w-fit"
          >
            Добавить преподавателя
          </ButtonUI>
        )}
      </div>

      {isAdmin && showCreateForm && (
        <ModalUI
          title="Новый преподаватель"
          onClose={() => {
            setShowCreateForm(false);
            setTeacherForm(emptyTeacherForm);
          }}
          className="max-w-md"
        >
          <div className="flex flex-col gap-3">
            <InputUI
              value={teacherForm.fullname}
              onChange={(event) =>
                setTeacherForm((prev) => ({
                  ...prev,
                  fullname: event.target.value,
                }))
              }
              placeholder="ФИО"
            />

            <InputUI
              value={teacherForm.email}
              onChange={(event) =>
                setTeacherForm((prev) => ({
                  ...prev,
                  email: event.target.value,
                }))
              }
              type="email"
              placeholder="Почта"
            />

            <InputUI
              value={teacherForm.password}
              onChange={(event) =>
                setTeacherForm((prev) => ({
                  ...prev,
                  password: event.target.value,
                }))
              }
              type="password"
              placeholder="Пароль"
              onEnter={handleCreateTeacher}
            />

            <ButtonUI onClick={handleCreateTeacher} disabled={isSaving}>
              {isSaving ? "Создание..." : "Создать"}
            </ButtonUI>
          </div>
        </ModalUI>
      )}

      {isLoading ? (
        <div className="bg-white border border-gray-300 text-center">
          <TextUI variant="desc">Загрузка...</TextUI>
        </div>
      ) : hasError ? (
        <div className="bg-white border border-gray-300 text-center">
          <TextUI variant="desc">
            Не удалось загрузить список преподавателей
          </TextUI>
        </div>
      ) : users.length === 0 ? (
        <div className="bg-white border border-gray-300 text-center">
          <TextUI variant="desc">Преподавателей пока нет</TextUI>
        </div>
      ) : (
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
          {users.map((user) => (
            <TeacherCard
              key={user.id}
              user={user}
              isAdmin={isAdmin}
              isFirstAdmin={user.id === firstAdminId}
              isSaving={isSaving}
              onClick={() => setViewingUser(user)}
              onEdit={startEdit}
              onDelete={handleDeleteUser}
            />
          ))}
        </div>
      )}

      {editingUser && (
        <ModalUI
          title="Редактирование преподавателя"
          subtitle={editingUser.fullname}
          onClose={() => setEditingUser(null)}
          className="max-w-2xl"
        >
          <TeacherEditCard
            user={editingUser}
            skills={skills}
            isSaving={isSaving}
            isFirstAdmin={editingUser.id === firstAdminId}
            onSave={handleSaveEdit}
            onCancel={() => setEditingUser(null)}
          />
        </ModalUI>
      )}

      {viewingUser && (
        <TeacherDetailsModal
          user={viewingUser}
          onClose={() => setViewingUser(null)}
        />
      )}
    </PageLayout>
  );
}

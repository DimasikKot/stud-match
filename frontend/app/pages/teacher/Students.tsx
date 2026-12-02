import { useEffect, useState } from "react";
import toast from "react-hot-toast";

import {
  createStudentProfiles,
  fetchStudent,
  fetchStudents,
  type StudentDetailResponse,
  type StudentResponse,
} from "@/shared/api/students";
import { getCurrentUser } from "@/shared/api/users";
import { PageLayout } from "@/shared/components/Layouts/PageLayout";
import { StudentCard } from "@/shared/components/StudentCard";
import { StudentDetailsModal } from "@/shared/components/StudentDetailsModal";
import { ButtonUI } from "@/shared/components/UI/ButtonUI";
import { TextUI } from "@/shared/components/UI/TextUI";

function hasEmptyProfile(skillsSet?: Record<string, unknown>) {
  return !skillsSet || Object.keys(skillsSet).length === 0;
}

export default function Students() {
  const [students, setStudents] = useState<StudentResponse[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [hasError, setHasError] = useState(false);
  const [isAdmin, setIsAdmin] = useState(false);
  const [isCreatingProfiles, setIsCreatingProfiles] = useState(false);

  const [selectedStudentId, setSelectedStudentId] = useState<number | null>(
    null,
  );
  const [studentDetails, setStudentDetails] =
    useState<StudentDetailResponse | null>(null);
  const [isDetailsLoading, setIsDetailsLoading] = useState(false);
  const [hasDetailsError, setHasDetailsError] = useState(false);

  useEffect(() => {
    fetchStudents()
      .then((response) => setStudents(response.data))
      .catch(() => setHasError(true))
      .finally(() => setIsLoading(false));

    getCurrentUser()
      .then((user) => setIsAdmin(user.role === "admin"))
      .catch(() => setIsAdmin(false));
  }, []);

  const handleCreateProfiles = async () => {
    setIsCreatingProfiles(true);
    const response = await createStudentProfiles().catch(() => null);

    if (response) {
      setStudents(response.data);
      toast.success("Цифровые профили студентов обновлены");
    }

    setIsCreatingProfiles(false);
  };

  const loadStudentDetails = (studentId: number) => {
    setStudentDetails(null);
    setHasDetailsError(false);
    setIsDetailsLoading(true);
    fetchStudent(studentId)
      .then(setStudentDetails)
      .catch(() => setHasDetailsError(true))
      .finally(() => setIsDetailsLoading(false));
  };

  const openStudent = (studentId: number) => {
    setSelectedStudentId(studentId);
    loadStudentDetails(studentId);
  };

  return (
    <PageLayout title="Студенты">
      <div className="mb-4 grid grid-cols-1 lg:grid-cols-2 gap-4">
        <TextUI variant="header">
          Студенты (
          {students.filter((s) => !hasEmptyProfile(s.skills_set)).length}/
          {students.length})
        </TextUI>

        {isAdmin && (
          <ButtonUI
            onClick={handleCreateProfiles}
            disabled={isCreatingProfiles}
            className="w-fit"
          >
            {isCreatingProfiles ? "Создание..." : "Создать профили"}
          </ButtonUI>
        )}
      </div>

      {isLoading ? (
        <div className="bg-white border border-gray-300 text-center">
          <TextUI variant="desc">Загрузка...</TextUI>
        </div>
      ) : hasError ? (
        <div className="bg-white border border-gray-300 text-center">
          <TextUI variant="desc">Не удалось загрузить список студентов</TextUI>
        </div>
      ) : students.length === 0 ? (
        <div className="bg-white border border-gray-300 text-center">
          <TextUI variant="desc">Студентов пока нет</TextUI>
        </div>
      ) : (
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
          {[...students]
            .sort(
              (a, b) =>
                Number(hasEmptyProfile(a.skills_set)) -
                Number(hasEmptyProfile(b.skills_set)),
            )
            .map((student) => (
              <StudentCard
                key={student.id}
                student={student}
                onClick={() => openStudent(student.id)}
              />
            ))}
        </div>
      )}

      {selectedStudentId !== null && (
        <StudentDetailsModal
          student={studentDetails}
          isLoading={isDetailsLoading}
          hasError={hasDetailsError}
          onClose={() => setSelectedStudentId(null)}
          onChanged={() => {
            if (selectedStudentId !== null) {
              loadStudentDetails(selectedStudentId);
            }
          }}
        />
      )}
    </PageLayout>
  );
}

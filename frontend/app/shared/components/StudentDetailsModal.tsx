import { useEffect, useState } from "react";
import toast from "react-hot-toast";

import {
  type StudentDetailResponse,
  type StudentFileResponse,
} from "@/shared/api/students";
import { deleteFile, fileDownloadUrl, fileViewUrl } from "@/shared/api/file";
import { fetchZips } from "@/shared/api/zips";
import { FileCard } from "@/shared/components/FileCard";
import { TextUI } from "@/shared/components/UI/TextUI";
import { ButtonUI } from "./UI/ButtonUI";
import { IconUI } from "./UI/IconUI";

export const StudentDetailsModal = ({
  student,
  isLoading,
  hasError,
  onClose,
  onChanged,
}: {
  student: StudentDetailResponse | null;
  isLoading: boolean;
  hasError: boolean;
  onClose: () => void;
  onChanged?: () => void;
}) => {
  const [zipNames, setZipNames] = useState<Record<number, string>>({});

  useEffect(() => {
    if (!student?.files.length) return;
    fetchZips()
      .then(({ data }) =>
        setZipNames(Object.fromEntries(data.map((zip) => [zip.id, zip.name]))),
      )
      .catch(() => {});
  }, [student]);

  const filesByZip = new Map<number, StudentFileResponse[]>();
  student?.files.forEach((file) => {
    const group = filesByZip.get(file.zip_id) ?? [];
    group.push(file);
    filesByZip.set(file.zip_id, group);
  });

  const handleDeleteFile = async (fileId: number) => {
    try {
      await deleteFile(fileId);
      toast.success("Файл удалён");
      onChanged?.();
    } catch {
      toast.error("Не удалось удалить файл");
    }
  };

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 p-4"
      onClick={onClose}
    >
      <div
        className="bg-white border border-gray-300 w-full max-w-6xl max-h-[85vh]
          flex flex-col overflow-hidden"
        onClick={(event) => event.stopPropagation()}
      >
        <div className="flex items-center justify-between gap-4 px-6 py-4 border-b border-gray-300">
          <div className="min-w-0">
            <TextUI variant="title" className="line-clamp-1">
              {student ? student.fullname : "Студент"}
            </TextUI>
            {student && (
              <TextUI variant="desc" className="mt-1">
                ID: {student.id} · Версия модели: {student.model_version}
              </TextUI>
            )}
          </div>

          <ButtonUI variant="icon" onClick={onClose} title="Закрыть">
            <IconUI size="24px" name="close" />
          </ButtonUI>
        </div>

        <div className="flex-1 overflow-y-auto px-6 py-4 flex flex-col gap-6">
          {isLoading ? (
            <TextUI variant="desc">Загрузка...</TextUI>
          ) : hasError ? (
            <TextUI variant="error">
              Не удалось загрузить данные студента
            </TextUI>
          ) : student ? (
            <>
              <div>
                <TextUI variant="header" className="mb-2">
                  Словарь навыков
                </TextUI>
                {student.skills_set &&
                Object.keys(student.skills_set).length > 0 ? (
                  <pre
                    className="bg-gray-50 border border-gray-200 p-4 text-sm
                    font-mono whitespace-pre-wrap wrap-break-word max-h-64 overflow-y-auto"
                  >
                    {JSON.stringify(student.skills_set, null, 2)}
                  </pre>
                ) : (
                  <TextUI variant="desc">Словарь навыков пуст</TextUI>
                )}
              </div>

              <div>
                <TextUI variant="header" className="mb-2">
                  Привязанные файлы ({student.files.length})
                </TextUI>

                {student.files.length === 0 ? (
                  <TextUI variant="desc">Файлы не привязаны</TextUI>
                ) : (
                  <div className="flex flex-col gap-4">
                    {[...filesByZip.entries()].map(([zipId, files]) => (
                      <div
                        key={zipId}
                        className="bg-gray-50 border border-gray-200 p-4"
                      >
                        <div className="flex items-baseline justify-between gap-4 mb-4">
                          <TextUI variant="subtitle">
                            {zipNames[zipId] ?? `Архив #${zipId}`}
                          </TextUI>
                          <TextUI variant="desc">Файлов: {files.length}</TextUI>
                        </div>

                        <div className="grid grid-cols-2 sm:grid-cols-3 gap-4">
                          {files.map((file) => (
                            <FileCard
                              key={file.id}
                              file={{
                                id: file.id,
                                name: file.name,
                                size: file.size,
                                status: file.status,
                                feature_set: file.feature_set,
                                other_student_fullnames:
                                  file.other_student_fullnames,
                              }}
                              onClick={() =>
                                window.open(fileViewUrl(file.id), "_blank")
                              }
                              onDownloadClick={() =>
                                window.open(fileDownloadUrl(file.id), "_blank")
                              }
                              onDeleteClick={() => handleDeleteFile(file.id)}
                            />
                          ))}
                        </div>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            </>
          ) : null}
        </div>
      </div>
    </div>
  );
};

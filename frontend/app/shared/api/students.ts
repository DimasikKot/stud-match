import api, { errorValidate } from "@/shared/api/axios";
import type { RustfsObjectStatusValue } from "@/shared/api/rustfsObjects";

export interface StudentResponse {
  id: number;
  fullname: string;
  skills_set: Record<string, unknown>;
}

export interface StudentListResponse {
  data: StudentResponse[];
}

export interface StudentFileResponse {
  id: number;
  name: string;
  size: number;
  status: RustfsObjectStatusValue;
  zip_id: number;
  feature_set: Record<string, unknown>;
  other_student_fullnames: string[];
}

export interface StudentDetailResponse {
  id: number;
  fullname: string;
  skills_set: Record<string, unknown>;
  model_version: string;
  files: StudentFileResponse[];
}

export const fetchStudents = async (): Promise<StudentListResponse> => {
  try {
    const { data } = await api.get<StudentListResponse>("/students/");
    return data;
  } catch (error) {
    errorValidate(error);
    throw error;
  }
};

export const fetchStudent = async (
  studentId: number,
): Promise<StudentDetailResponse> => {
  try {
    const { data } = await api.get<StudentDetailResponse>(
      `/students/${studentId}`,
    );
    return data;
  } catch (error) {
    errorValidate(error);
    throw error;
  }
};

export const createStudentProfiles = async (): Promise<StudentListResponse> => {
  try {
    const { data } = await api.get<StudentListResponse>(
      "/students/create-profiles",
    );
    return data;
  } catch (error) {
    errorValidate(error);
    throw error;
  }
};

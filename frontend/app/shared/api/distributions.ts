import api, { errorValidate } from "@/shared/api/axios";

export type DistributionStatusValue =
  "not_started" | "queued" | "distributing" | "distributed" | "failed";

export const DISTRIBUTION_STATUS_LABELS: Record<
  DistributionStatusValue,
  string
> = {
  not_started: "Не начато",
  queued: "В очереди",
  distributing: "Распределяется",
  distributed: "Распределено",
  failed: "Ошибка",
};

export const DISTRIBUTION_STATUS_CLASSES: Record<
  DistributionStatusValue,
  string
> = {
  not_started: "text-gray-600",
  queued: "text-blue-700",
  distributing: "text-amber-600",
  distributed: "text-green-700",
  failed: "text-red-600",
};

export type DistributionAlgorithm =
  "matching-v4" | "matching-v5" | "matching-v6";

export interface DistributionSettings {
  cover_all_students?: boolean;
  cover_all_teachers?: boolean;
  noise_scale?: number;
  seed?: number | null;
  max_projects_per_teacher?: number;
  algorithm?: DistributionAlgorithm;
  unbound_project_ids?: number[];
  bound_project_teacher_ids?: Record<number, number>;
}

export interface DistributionResponse {
  id: number;
  name: string;
  status: DistributionStatusValue;
  selected_project_ids: number[];
  selected_student_ids: number[];
  selected_teacher_ids: number[];
  settings_set: DistributionSettings;
  result_set: Record<string, unknown> | unknown[];
  model_version: string;
  updated_at: string;
}

export interface DistributionListItem {
  id: number;
  name: string;
  status: DistributionStatusValue;
  student_count: number;
  project_count: number;
  teacher_count: number;
  updated_at: string;
}

export const toDistributionListItem = (
  distribution: DistributionResponse,
): DistributionListItem => ({
  id: distribution.id,
  name: distribution.name,
  status: distribution.status,
  student_count: distribution.selected_student_ids.length,
  project_count: distribution.selected_project_ids.length,
  teacher_count: distribution.selected_teacher_ids.length,
  updated_at: distribution.updated_at,
});

export interface DistributionListResponse {
  data: DistributionListItem[];
}

export interface DistributionRequest {
  name: string;
  selected_project_ids: number[];
  selected_student_ids: number[];
  selected_teacher_ids: number[];
  settings_set?: DistributionSettings;
}

export const fetchDistributions =
  async (): Promise<DistributionListResponse> => {
    try {
      const { data } =
        await api.get<DistributionListResponse>("/distributions/");
      return data;
    } catch (error) {
      errorValidate(error);
      throw error;
    }
  };

export const fetchDistribution = async (
  distributionId: number,
): Promise<DistributionResponse> => {
  try {
    const { data } = await api.get<DistributionResponse>(
      `/distributions/${distributionId}`,
    );
    return data;
  } catch (error) {
    errorValidate(error);
    throw error;
  }
};

export const createDistribution = async (
  payload: DistributionRequest,
): Promise<DistributionResponse> => {
  try {
    const { data } = await api.post<DistributionResponse>(
      "/distributions/",
      payload,
    );
    return data;
  } catch (error) {
    errorValidate(error);
    throw error;
  }
};

export const updateDistribution = async (
  distributionId: number,
  payload: Partial<DistributionRequest>,
): Promise<DistributionResponse> => {
  try {
    const { data } = await api.patch<DistributionResponse>(
      `/distributions/${distributionId}`,
      payload,
    );
    return data;
  } catch (error) {
    errorValidate(error);
    throw error;
  }
};

export const deleteDistribution = async (
  distributionId: number,
): Promise<void> => {
  try {
    await api.delete(`/distributions/${distributionId}`);
  } catch (error) {
    errorValidate(error);
    throw error;
  }
};

export const runDistribution = async (
  distributionId: number,
): Promise<DistributionResponse> => {
  try {
    const { data } = await api.post<DistributionResponse>(
      `/distributions/${distributionId}/run`,
    );
    return data;
  } catch (error) {
    errorValidate(error);
    throw error;
  }
};

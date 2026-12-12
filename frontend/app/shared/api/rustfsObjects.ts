import api, { errorValidate } from "@/shared/api/axios";
import type { MessageResponse } from "@/shared/api/file";

export const RustfsObjectStatus = {
  NotExtracted: "not_extracted",
  Failed: "failed",
  Queued: "queued",
  Extracting: "extracting",
  Skipped: "skipped",
  Extracted: "extracted",
} as const;

export const STATUS_LABELS: Record<RustfsObjectStatusValue, string> = {
  [RustfsObjectStatus.NotExtracted]: "Не извлечено",
  [RustfsObjectStatus.Failed]: "Ошибки",
  [RustfsObjectStatus.Queued]: "В очереди",
  [RustfsObjectStatus.Extracting]: "Извлечение",
  [RustfsObjectStatus.Skipped]: "Пропущено",
  [RustfsObjectStatus.Extracted]: "Извлечено",
};

export type RustfsObjectStatusValue =
  (typeof RustfsObjectStatus)[keyof typeof RustfsObjectStatus];

export interface RustfsObjectResponse {
  id: number;
  size: number;
  filename: string;
  status: RustfsObjectStatusValue;
  model_version: string;
  updated_at: string;
  student_fullnames: string[];
}

export interface RustfsObjectFeaturesResponse {
  feature_set: Record<string, unknown> | null;
  model_version: string | null;
}

export interface RustfsObjectsResponse {
  count: number;
  data: RustfsObjectResponse[];
}

const BACKEND_URL =
  import.meta.env.VITE_BACKEND_URL ?? "https://localhost/backend/api/v1";

export const rustfsObjectViewUrl = (rustfsObjectId: number) =>
  `${BACKEND_URL}/rustfs-objects/${rustfsObjectId}/view`;

export const rustfsObjectDownloadUrl = (rustfsObjectId: number) =>
  `${BACKEND_URL}/rustfs-objects/${rustfsObjectId}/download`;

export const fetchRustfsObjects = async (
  status: RustfsObjectStatusValue,
  details = false,
): Promise<RustfsObjectsResponse | undefined> => {
  try {
    const { data } = await api.get<RustfsObjectsResponse>(
      `/rustfs-objects/?status=${status}${details ? "&details=true" : ""}`,
    );
    return data;
  } catch (error) {
    errorValidate(error);
  }
};

export const fetchRustfsObjectFeatures = async (
  rustfsObjectId: number,
): Promise<RustfsObjectFeaturesResponse> => {
  try {
    const { data } = await api.get<RustfsObjectFeaturesResponse>(
      `/rustfs-objects/${rustfsObjectId}/features`,
    );
    return data;
  } catch (error) {
    errorValidate(error);
    throw error;
  }
};

export const deleteRustfsObject = async (
  rustfsObjectId: number,
): Promise<MessageResponse | undefined> => {
  try {
    const { data } = await api.delete<MessageResponse>(
      `/rustfs-objects/${rustfsObjectId}`,
    );
    return data;
  } catch (error) {
    errorValidate(error);
  }
};

export const deleteMissingRustfsObjects = async (): Promise<
  MessageResponse | undefined
> => {
  try {
    const { data } = await api.post<MessageResponse>(
      `/rustfs-objects/delete-missing`,
    );
    return data;
  } catch (error) {
    errorValidate(error);
  }
};

export const extractFeatures = async (
  status: RustfsObjectStatusValue = RustfsObjectStatus.NotExtracted,
): Promise<MessageResponse | undefined> => {
  try {
    const { data } = await api.post<MessageResponse>(
      `/rustfs-objects/extract-features?status=${status}`,
    );
    return data;
  } catch (error) {
    errorValidate(error);
  }
};

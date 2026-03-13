import apiClient from "./apiClient";
import type { DocumentUploadResponse } from "@/types/document";

export async function uploadDocument(file: File): Promise<DocumentUploadResponse> {
  const form = new FormData();
  form.append("file", file);

  const { data } = await apiClient.post<DocumentUploadResponse>("/api/upload", form, {
    headers: { "Content-Type": "multipart/form-data" },
  });
  return data;
}
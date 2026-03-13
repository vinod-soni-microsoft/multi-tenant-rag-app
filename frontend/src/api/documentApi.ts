import apiClient from "./apiClient";
import type { DocumentMeta } from "@/types/document";

export interface DocumentListResponse {
  documents: DocumentMeta[];
}

export async function listDocuments(): Promise<DocumentMeta[]> {
  const { data } = await apiClient.get<DocumentListResponse>("/api/documents");
  return data.documents;
}

export async function deleteDocument(filename: string): Promise<void> {
  await apiClient.delete(`/api/documents/${encodeURIComponent(filename)}`);
}

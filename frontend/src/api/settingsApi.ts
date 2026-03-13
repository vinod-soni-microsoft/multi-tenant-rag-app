import apiClient from "./apiClient";
import type { ThreadStoreSettings } from "@/types/settings";

export async function getThreadStoreSettings(): Promise<ThreadStoreSettings> {
  const { data } = await apiClient.get<ThreadStoreSettings>(
    "/api/settings/thread-store",
  );
  return data;
}

export async function setThreadStoreBackend(
  backend: string,
): Promise<{ active: string }> {
  const { data } = await apiClient.put<{ active: string }>(
    "/api/settings/thread-store",
    { backend },
  );
  return data;
}

export async function startNewChat(): Promise<void> {
  await apiClient.post("/api/chat/new");
}

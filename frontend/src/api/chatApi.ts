import apiClient from "./apiClient";
import type { ChatRequest, ChatResponse, ThreadSummary, ThreadMessage } from "@/types/chat";

export async function sendChatMessage(message: string): Promise<ChatResponse> {
  const payload: ChatRequest = { message };
  const { data } = await apiClient.post<ChatResponse>("/api/chat", payload);
  return data;
}

/** Fetch the list of past conversation threads for the current user. */
export async function fetchChatHistory(): Promise<ThreadSummary[]> {
  const { data } = await apiClient.get<ThreadSummary[]>("/api/chat/history");
  return data;
}

/** Resume a previous thread – sets it as the active conversation. */
export async function resumeThread(threadId: string): Promise<void> {
  await apiClient.post(`/api/chat/history/${threadId}/resume`);
}

/** Load all messages from a Foundry thread. */
export async function fetchThreadMessages(threadId: string): Promise<ThreadMessage[]> {
  const { data } = await apiClient.get<ThreadMessage[]>(
    `/api/chat/history/${threadId}/messages`,
  );
  return data;
}

/** Delete a single thread from the user's history. */
export async function deleteHistoryEntry(threadId: string): Promise<void> {
  await apiClient.delete(`/api/chat/history/${threadId}`);
}
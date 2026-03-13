import React, { useEffect, useState, useCallback } from "react";
import { useNavigate } from "react-router-dom";
import { fetchChatHistory, deleteHistoryEntry } from "@/api/chatApi";
import { useChat } from "@/hooks/useChat";
import Spinner from "@/components/common/Spinner";
import ErrorBanner from "@/components/common/ErrorBanner";
import type { ThreadSummary } from "@/types/chat";

/** Format a UNIX-epoch timestamp (seconds) into a human-readable string. */
function formatDate(ts: number): string {
  if (!ts) return "";
  // Backend may send seconds or milliseconds — normalise to ms.
  const ms = ts > 1e12 ? ts : ts * 1000;
  return new Date(ms).toLocaleString();
}

const ChatHistoryPage: React.FC = () => {
  const navigate = useNavigate();
  const { resumeThread } = useChat();
  const [threads, setThreads] = useState<ThreadSummary[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await fetchChatHistory();
      setThreads(data);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to load history");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  const handleResume = async (threadId: string) => {
    try {
      await resumeThread(threadId);
      navigate("/chat");
    } catch {
      setError("Failed to resume conversation");
    }
  };

  const handleDelete = async (threadId: string) => {
    try {
      await deleteHistoryEntry(threadId);
      setThreads((prev) => prev.filter((t) => t.thread_id !== threadId));
    } catch {
      setError("Failed to delete conversation");
    }
  };

  return (
    <div className="flex flex-1 flex-col overflow-hidden">
      {/* Header */}
      <div className="flex items-center justify-between border-b border-gray-200 bg-white px-4 py-2">
        <h2 className="text-sm font-medium text-gray-700">Chat History</h2>
        <button
          onClick={load}
          disabled={loading}
          className="rounded bg-gray-100 px-3 py-1 text-xs font-medium text-gray-600 hover:bg-gray-200 disabled:opacity-40"
        >
          Refresh
        </button>
      </div>

      {/* Content */}
      <div className="flex-1 overflow-y-auto p-4">
        {loading && <Spinner />}
        {error && <ErrorBanner message={error} />}

        {!loading && threads.length === 0 && (
          <p className="text-center text-sm text-gray-500">
            No previous conversations found.
          </p>
        )}

        <ul className="space-y-2">
          {threads.map((t) => (
            <li
              key={t.thread_id}
              className="flex items-center justify-between rounded-lg border border-gray-200 bg-white px-4 py-3 shadow-sm hover:bg-gray-50"
            >
              <button
                onClick={() => handleResume(t.thread_id)}
                className="flex-1 text-left"
              >
                <p className="truncate text-sm font-medium text-gray-800">
                  {t.title || "Untitled conversation"}
                </p>
                <p className="mt-0.5 text-xs text-gray-400">
                  {formatDate(t.updated_at)}
                </p>
              </button>

              <button
                onClick={() => handleDelete(t.thread_id)}
                className="ml-3 rounded px-2 py-1 text-xs text-red-500 hover:bg-red-50"
                title="Delete"
              >
                ✕
              </button>
            </li>
          ))}
        </ul>
      </div>
    </div>
  );
};

export default ChatHistoryPage;

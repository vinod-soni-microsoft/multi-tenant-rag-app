import React, { useEffect, useState, useCallback } from "react";
import {
  getThreadStoreSettings,
  setThreadStoreBackend,
} from "@/api/settingsApi";
import type { ThreadStoreSettings } from "@/types/settings";

const LABELS: Record<string, string> = {
  redis: "Redis",
  cosmosdb: "Cosmos DB",
};

const ThreadStoreToggle: React.FC = () => {
  const [settings, setSettings] = useState<ThreadStoreSettings | null>(null);
  const [loading, setLoading] = useState(true);
  const [switching, setSwitching] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const fetchSettings = useCallback(async () => {
    try {
      setLoading(true);
      const data = await getThreadStoreSettings();
      setSettings(data);
      setError(null);
    } catch {
      setError("Failed to load thread-store settings");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    fetchSettings();
  }, [fetchSettings]);

  const handleSwitch = async (backend: string) => {
    if (!settings || backend === settings.active) return;
    try {
      setSwitching(true);
      setError(null);
      const result = await setThreadStoreBackend(backend);
      setSettings((prev) =>
        prev ? { ...prev, active: result.active } : prev,
      );
    } catch {
      setError("Failed to switch thread-store backend");
    } finally {
      setSwitching(false);
    }
  };

  if (loading) {
    return (
      <div className="animate-pulse text-sm text-gray-400">
        Loading thread-store settings…
      </div>
    );
  }

  if (!settings || settings.available.length === 0) {
    return (
      <div className="text-sm text-gray-500">
        No thread-store backends are available.
      </div>
    );
  }

  return (
    <div className="rounded-lg border border-gray-200 bg-white p-6 shadow-sm">
      <h3 className="mb-1 text-lg font-semibold text-gray-900">
        Thread Persistence Backend
      </h3>
      <p className="mb-4 text-sm text-gray-500">
        Choose where conversation thread IDs are stored. Switching clears
        the active thread for all users (conversations restart).
      </p>

      {error && (
        <div className="mb-4 rounded bg-red-50 px-3 py-2 text-sm text-red-700">
          {error}
        </div>
      )}

      <div className="flex gap-3">
        {settings.available.map((backend) => {
          const isActive = backend === settings.active;
          return (
            <button
              key={backend}
              disabled={switching}
              onClick={() => handleSwitch(backend)}
              className={`flex-1 rounded-lg border-2 px-4 py-3 text-sm font-medium transition-colors ${
                isActive
                  ? "border-blue-600 bg-blue-50 text-blue-700"
                  : "border-gray-200 bg-white text-gray-600 hover:border-gray-300 hover:bg-gray-50"
              } disabled:opacity-50`}
            >
              <div className="flex items-center justify-center gap-2">
                <span
                  className={`h-3 w-3 rounded-full ${
                    isActive ? "bg-blue-600" : "bg-gray-300"
                  }`}
                />
                {LABELS[backend] ?? backend}
              </div>
              {isActive && (
                <span className="mt-1 block text-xs text-blue-500">
                  Active
                </span>
              )}
            </button>
          );
        })}
      </div>
    </div>
  );
};

export default ThreadStoreToggle;

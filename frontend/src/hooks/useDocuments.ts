import { useEffect, useState, useCallback } from "react";
import type { DocumentMeta } from "@/types/document";
import { listDocuments, deleteDocument } from "@/api/documentApi";

export function useDocuments() {
  const [documents, setDocuments] = useState<DocumentMeta[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const refresh = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const docs = await listDocuments();
      setDocuments(docs);
    } catch (err: any) {
      const msg = err?.response?.data?.error || "Failed to load documents";
      setError(msg);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    refresh();
  }, [refresh]);

  const remove = useCallback(
    async (filename: string) => {
      try {
        await deleteDocument(filename);
        await refresh();
      } catch {
        setError("Failed to delete document");
      }
    },
    [refresh],
  );

  return { documents, loading, error, refresh, remove };
}

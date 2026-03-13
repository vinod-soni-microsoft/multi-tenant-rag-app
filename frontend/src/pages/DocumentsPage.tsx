import React from "react";
import { useDocuments } from "@/hooks/useDocuments";
import DocumentList from "@/components/upload/DocumentList";
import Spinner from "@/components/common/Spinner";
import ErrorBanner from "@/components/common/ErrorBanner";

const DocumentsPage: React.FC = () => {
  const { documents, loading, error, remove } = useDocuments();

  return (
    <div className="p-6">
      <h1 className="mb-4 text-2xl font-bold">Your Documents</h1>
      {loading && <Spinner />}
      {error && <ErrorBanner message={error} />}
      {!loading && <DocumentList documents={documents} onDelete={remove} />}
    </div>
  );
};

export default DocumentsPage;
import React, { useCallback } from "react";
import { useUpload } from "@/hooks/useUpload";
import UploadDropzone from "@/components/upload/UploadDropzone";
import UploadProgress from "@/components/upload/UploadProgress";
import DocumentList from "@/components/upload/DocumentList";
import ErrorBanner from "@/components/common/ErrorBanner";

const UploadPage: React.FC = () => {
  const { isUploading, error, recentUploads, upload, clearError } = useUpload();

  const handleFiles = useCallback(
    (files: File[]) => {
      files.forEach((f) => upload(f));
    },
    [upload],
  );

  return (
    <div className="p-6">
      <h1 className="mb-4 text-2xl font-bold">Upload Documents</h1>
      {error && <ErrorBanner message={error} onDismiss={clearError} />}
      <UploadDropzone onFilesAccepted={handleFiles} disabled={isUploading} />
      <UploadProgress isUploading={isUploading} />

      {recentUploads.length > 0 && (
        <div className="mt-6">
          <h2 className="mb-2 text-lg font-semibold">Recently Uploaded</h2>
          <DocumentList documents={recentUploads} />
        </div>
      )}
    </div>
  );
};

export default UploadPage;
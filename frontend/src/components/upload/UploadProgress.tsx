import React from "react";

interface Props {
  isUploading: boolean;
}

const UploadProgress: React.FC<Props> = ({ isUploading }) => {
  if (!isUploading) return null;

  return (
    <div className="mt-4 flex items-center gap-2 text-sm text-gray-600">
      <div className="h-4 w-4 animate-spin rounded-full border-2 border-blue-500 border-t-transparent" />
      Uploading...
    </div>
  );
};

export default UploadProgress;
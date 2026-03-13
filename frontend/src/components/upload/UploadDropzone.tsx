import React, { useCallback } from "react";
import { useDropzone } from "react-dropzone";

interface Props {
  onFilesAccepted: (files: File[]) => void;
  disabled?: boolean;
}

const UploadDropzone: React.FC<Props> = ({ onFilesAccepted, disabled }) => {
  const onDrop = useCallback(
    (accepted: File[]) => onFilesAccepted(accepted),
    [onFilesAccepted],
  );

  const { getRootProps, getInputProps, isDragActive } = useDropzone({
    onDrop,
    accept: {
      "application/pdf": [".pdf"],
      "text/plain": [".txt"],
    },
    disabled,
  });

  return (
    <div
      {...getRootProps()}
      className={`cursor-pointer rounded-lg border-2 border-dashed p-8 text-center transition ${
        isDragActive
          ? "border-blue-500 bg-blue-50"
          : "border-gray-300 bg-white hover:border-gray-400"
      } ${disabled ? "opacity-50" : ""}`}
    >
      <input {...getInputProps()} />
      {isDragActive ? (
        <p className="text-blue-600">Drop files here...</p>
      ) : (
        <p className="text-gray-500">
          Drag &amp; drop PDF or TXT files here, or click to select.
        </p>
      )}
    </div>
  );
};

export default UploadDropzone;
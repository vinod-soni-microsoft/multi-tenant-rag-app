import { useCallback } from "react";
import { useSelector, useDispatch } from "react-redux";
import type { RootState, AppDispatch } from "@/store/store";
import { uploadFile, clearUploadError } from "@/store/uploadSlice";

export function useUpload() {
  const dispatch = useDispatch<AppDispatch>();
  const { isUploading, error, recentUploads } = useSelector(
    (s: RootState) => s.upload,
  );

  const upload = useCallback(
    (file: File) => dispatch(uploadFile(file)),
    [dispatch],
  );

  const clearError = useCallback(
    () => dispatch(clearUploadError()),
    [dispatch],
  );

  return { isUploading, error, recentUploads, upload, clearError };
}

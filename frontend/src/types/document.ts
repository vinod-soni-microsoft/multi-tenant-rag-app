/** Matches backend DocumentMetadata / DocumentUploadResponse. */

export interface DocumentMeta {
  id: string;
  user_id: string;
  filename: string;
  content_type: string;
  blob_url: string;
  size_bytes: number;
  uploaded_at: string;
  chunk_count: number;
  status: string;
}

/** Flat response returned by POST /api/upload. */
export interface DocumentUploadResponse {
  document_id: string;
  filename: string;
  chunk_count: number;
  message: string;
}

/** Lightweight record kept in Redux after a successful upload. */
export interface RecentUpload {
  document_id: string;
  filename: string;
  chunk_count: number;
}
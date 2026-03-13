import { createSlice, createAsyncThunk } from "@reduxjs/toolkit";
import { uploadDocument } from "@/api/uploadApi";
import type { RecentUpload } from "@/types/document";

interface UploadState {
  isUploading: boolean;
  error: string | null;
  recentUploads: RecentUpload[];
}

const initialState: UploadState = {
  isUploading: false,
  error: null,
  recentUploads: [],
};

export const uploadFile = createAsyncThunk<
  RecentUpload,
  File,
  { rejectValue: string }
>("upload/uploadFile", async (file, { rejectWithValue }) => {
  try {
    const resp = await uploadDocument(file);
    return {
      document_id: resp.document_id,
      filename: resp.filename,
      chunk_count: resp.chunk_count,
    };
  } catch (err: unknown) {
    const msg = err instanceof Error ? err.message : "Upload failed";
    return rejectWithValue(msg);
  }
});

const uploadSlice = createSlice({
  name: "upload",
  initialState,
  reducers: {
    clearUploadError(state) {
      state.error = null;
    },
  },
  extraReducers: (builder) => {
    builder
      .addCase(uploadFile.pending, (state) => {
        state.isUploading = true;
        state.error = null;
      })
      .addCase(uploadFile.fulfilled, (state, action) => {
        state.isUploading = false;
        state.recentUploads.unshift(action.payload);
      })
      .addCase(uploadFile.rejected, (state, action) => {
        state.isUploading = false;
        state.error = action.payload ?? "Upload failed";
      });
  },
});

export const { clearUploadError } = uploadSlice.actions;
export default uploadSlice.reducer;
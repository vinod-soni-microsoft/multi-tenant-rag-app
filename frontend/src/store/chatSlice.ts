import { createSlice, createAsyncThunk } from "@reduxjs/toolkit";
import { sendChatMessage, resumeThread, fetchThreadMessages } from "@/api/chatApi";
import { startNewChat } from "@/api/settingsApi";
import type { ChatBubble, ChatResponse, ThreadMessage } from "@/types/chat";
import { v4 as uuidv4 } from "./uuid";

/** Tiny inline uuid v4 – avoids adding a dependency. */
// We keep a small helper in store/uuid.ts (created below).

interface ChatState {
  messages: ChatBubble[];
  loading: boolean;
  error: string | null;
}

const initialState: ChatState = {
  messages: [],
  loading: false,
  error: null,
};

export const sendMessage = createAsyncThunk<
  ChatResponse,
  string,
  { rejectValue: string }
>("chat/sendMessage", async (message, { rejectWithValue }) => {
  try {
    return await sendChatMessage(message);
  } catch (err: unknown) {
    const msg = err instanceof Error ? err.message : "Chat request failed";
    return rejectWithValue(msg);
  }
});

/** Call the backend to clear the stored thread, then reset local state. */
export const newChat = createAsyncThunk<void, void, { rejectValue: string }>(
  "chat/newChat",
  async (_, { rejectWithValue }) => {
    try {
      await startNewChat();
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : "Failed to start new chat";
      return rejectWithValue(msg);
    }
  },
);

/** Resume a previous thread and load its messages into the chat window. */
export const loadThread = createAsyncThunk<
  ThreadMessage[],
  string,
  { rejectValue: string }
>("chat/loadThread", async (threadId, { rejectWithValue }) => {
  try {
    await resumeThread(threadId);
    return await fetchThreadMessages(threadId);
  } catch (err: unknown) {
    const msg = err instanceof Error ? err.message : "Failed to load thread";
    return rejectWithValue(msg);
  }
});

const chatSlice = createSlice({
  name: "chat",
  initialState,
  reducers: {},
  extraReducers: (builder) => {
    builder
      .addCase(sendMessage.pending, (state, action) => {
        state.loading = true;
        state.error = null;
        // Optimistically add the user message.
        state.messages.push({
          id: uuidv4(),
          role: "user",
          content: action.meta.arg,
          timestamp: Date.now(),
        });
      })
      .addCase(sendMessage.fulfilled, (state, action) => {
        state.loading = false;
        state.messages.push({
          id: uuidv4(),
          role: "assistant",
          content: action.payload.answer,
          citations: action.payload.citations,
          timestamp: Date.now(),
        });
      })
      .addCase(sendMessage.rejected, (state, action) => {
        state.loading = false;
        state.error = action.payload ?? "Unknown error";
      })
      .addCase(newChat.fulfilled, (state) => {
        state.messages = [];
        state.error = null;
      })
      // ── loadThread ───────────────────────────────────────────────
      .addCase(loadThread.pending, (state) => {
        state.loading = true;
        state.error = null;
        state.messages = [];
      })
      .addCase(loadThread.fulfilled, (state, action) => {
        state.loading = false;
        state.messages = action.payload.map((m) => ({
          id: uuidv4(),
          role: m.role === "user" ? "user" : "assistant",
          content: m.content,
          citations: m.citations,
          timestamp: Date.now(),
        }));
      })
      .addCase(loadThread.rejected, (state, action) => {
        state.loading = false;
        state.error = action.payload ?? "Failed to load thread";
      });
  },
});

export default chatSlice.reducer;
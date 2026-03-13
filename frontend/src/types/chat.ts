/** Matches backend ChatMessage / ChatRequest / ChatResponse models. */

export interface ChatRequest {
  message: string;
}

export interface Citation {
  chunkId: string;
  documentId: string;
  filename: string;
  snippet: string;
  score: number;
}

export interface ChatResponse {
  answer: string;
  citations: Citation[];
  thread_id?: string | null;
}

export interface ChatBubble {
  id: string;
  role: "user" | "assistant";
  content: string;
  citations?: Citation[];
  timestamp: number;
}

/** A saved conversation thread shown in Chat History. */
export interface ThreadSummary {
  thread_id: string;
  title: string;
  created_at: number;
  updated_at: number;
}

/** A single message fetched from the Foundry thread. */
export interface ThreadMessage {
  role: "user" | "assistant";
  content: string;
  citations?: Citation[];
}
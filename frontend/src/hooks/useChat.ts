import { useCallback } from "react";
import { useSelector, useDispatch } from "react-redux";
import type { RootState, AppDispatch } from "@/store/store";
import { sendMessage, newChat, loadThread } from "@/store/chatSlice";

export function useChat() {
  const dispatch = useDispatch<AppDispatch>();
  const { messages, loading, error } = useSelector((s: RootState) => s.chat);

  const send = useCallback(
    (text: string) => {
      dispatch(sendMessage(text));
    },
    [dispatch],
  );

  /** Clear the server-side thread AND the local messages. */
  const resetChat = useCallback(() => {
    dispatch(newChat());
  }, [dispatch]);

  /** Resume a previous thread and load its messages into the chat window. */
  const resumeThread = useCallback(
    (threadId: string) => dispatch(loadThread(threadId)),
    [dispatch],
  );

  return { messages, loading, error, send, resetChat, resumeThread };
}

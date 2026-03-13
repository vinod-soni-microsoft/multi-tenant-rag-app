import React, { useEffect, useRef } from "react";
import type { ChatBubble } from "@/types/chat";
import ChatMessage from "./ChatMessage";

interface Props {
  messages: ChatBubble[];
}

const ChatWindow: React.FC<Props> = ({ messages }) => {
  const bottomRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages]);

  if (messages.length === 0) {
    return (
      <div className="flex flex-1 items-center justify-center text-gray-400">
        Ask a question to get started.
      </div>
    );
  }

  return (
    <div className="flex-1 overflow-y-auto p-4">
      {messages.map((m) => (
        <ChatMessage key={m.id} bubble={m} />
      ))}
      <div ref={bottomRef} />
    </div>
  );
};

export default ChatWindow;
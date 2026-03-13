import React from "react";
import type { ChatBubble } from "@/types/chat";
import CitationCard from "./CitationCard";

interface Props {
  bubble: ChatBubble;
}

const ChatMessage: React.FC<Props> = ({ bubble }) => {
  const isUser = bubble.role === "user";

  return (
    <div className={`flex ${isUser ? "justify-end" : "justify-start"} mb-4`}>
      <div
        className={`max-w-[75%] rounded-lg px-4 py-2 ${
          isUser
            ? "bg-blue-600 text-white"
            : "bg-gray-100 text-gray-900"
        }`}
      >
        <p className="whitespace-pre-wrap">{bubble.content}</p>

        {bubble.citations && bubble.citations.length > 0 && (
          <div className="mt-2 space-y-1">
            {bubble.citations.map((c) => (
              <CitationCard key={c.chunkId} citation={c} />
            ))}
          </div>
        )}
      </div>
    </div>
  );
};

export default ChatMessage;
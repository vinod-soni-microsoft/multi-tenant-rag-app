import React from "react";
import { useChat } from "@/hooks/useChat";
import ChatWindow from "@/components/chat/ChatWindow";
import ChatInput from "@/components/chat/ChatInput";
import ErrorBanner from "@/components/common/ErrorBanner";
import Spinner from "@/components/common/Spinner";

const ChatPage: React.FC = () => {
  const { messages, loading, error, send, resetChat } = useChat();

  return (
    <div className="flex flex-1 flex-col overflow-hidden">
      {/* Header bar with New Chat button */}
      <div className="flex items-center justify-between border-b border-gray-200 bg-white px-4 py-2">
        <h2 className="text-sm font-medium text-gray-700">Chat</h2>
        <button
          onClick={resetChat}
          disabled={loading || messages.length === 0}
          className="rounded bg-gray-100 px-3 py-1 text-xs font-medium text-gray-600 hover:bg-gray-200 disabled:opacity-40"
        >
          New Chat
        </button>
      </div>
      <ChatWindow messages={messages} />
      {loading && <Spinner />}
      {error && <ErrorBanner message={error} />}
      <ChatInput onSend={send} disabled={loading} />
    </div>
  );
};

export default ChatPage;
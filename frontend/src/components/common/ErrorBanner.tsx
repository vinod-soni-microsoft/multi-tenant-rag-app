import React from "react";

interface Props {
  message: string;
  onDismiss?: () => void;
}

const ErrorBanner: React.FC<Props> = ({ message, onDismiss }) => (
  <div className="flex items-center justify-between rounded-md bg-red-100 px-4 py-3 text-red-700">
    <span>{message}</span>
    {onDismiss && (
      <button onClick={onDismiss} className="ml-4 font-bold">
        &times;
      </button>
    )}
  </div>
);

export default ErrorBanner;
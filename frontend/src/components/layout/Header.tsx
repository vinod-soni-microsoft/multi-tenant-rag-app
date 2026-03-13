import React from "react";
import { useAuth } from "@/auth/useAuth";

const Header: React.FC = () => {
  const { user, isAuthenticated, logout } = useAuth();

  return (
    <header className="flex items-center justify-between bg-gray-900 px-6 py-3 text-white">
      <h1 className="text-lg font-semibold">Multi-Tenant RAG App</h1>

      {isAuthenticated && (
        <div className="flex items-center gap-4">
          <span className="text-sm text-gray-300">{user?.displayName}</span>
          <button
            onClick={logout}
            className="rounded bg-gray-700 px-3 py-1 text-sm hover:bg-gray-600"
          >
            Logout
          </button>
        </div>
      )}
    </header>
  );
};

export default Header;
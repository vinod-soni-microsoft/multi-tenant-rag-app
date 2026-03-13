import React from "react";
import { NavLink } from "react-router-dom";
import { useAuth } from "@/auth/useAuth";

const linkClass = ({ isActive }: { isActive: boolean }) =>
  `block rounded px-4 py-2 text-sm ${
    isActive ? "bg-gray-700 text-white" : "text-gray-300 hover:bg-gray-700"
  }`;

const Sidebar: React.FC = () => {
  const { isAuthenticated } = useAuth();

  if (!isAuthenticated) return null;

  return (
    <nav className="w-56 shrink-0 bg-gray-800 p-4">
      <ul className="space-y-1">
        <li>
          <NavLink to="/chat" className={linkClass}>
            Chat
          </NavLink>
        </li>
        <li>
          <NavLink to="/upload" className={linkClass}>
            Upload
          </NavLink>
        </li>
        <li>
          <NavLink to="/documents" className={linkClass}>
            Documents
          </NavLink>
        </li>
        <li>
          <NavLink to="/settings" className={linkClass}>
            Settings
          </NavLink>
        </li>
        <li>
          <NavLink to="/chat-history" className={linkClass}>
            Chat History
          </NavLink>
        </li>
      </ul>
    </nav>
  );
};

export default Sidebar;
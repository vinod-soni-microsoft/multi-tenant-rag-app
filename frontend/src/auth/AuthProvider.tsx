import React, { useState, useCallback, useMemo, type ReactNode } from "react";
import { AuthContext, type AuthState } from "./AuthContext";
import type { User } from "@/types/user";

const TOKEN_KEY = "rag_token";

function parseDevToken(token: string): User | null {
  if (!token.startsWith("dev-")) return null;
  const userId = token.slice(4);
  return { userId, displayName: userId, email: `${userId}@dev.local` };
}

export const AuthProvider: React.FC<{ children: ReactNode }> = ({ children }) => {
  const [token, setToken] = useState<string | null>(() => localStorage.getItem(TOKEN_KEY));
  const [user, setUser] = useState<User | null>(() => {
    const saved = localStorage.getItem(TOKEN_KEY);
    return saved ? parseDevToken(saved) : null;
  });

  const login = useCallback((userId: string) => {
    const devToken = `dev-${userId}`;
    localStorage.setItem(TOKEN_KEY, devToken);
    setToken(devToken);
    setUser(parseDevToken(devToken));
  }, []);

  const logout = useCallback(() => {
    localStorage.removeItem(TOKEN_KEY);
    setToken(null);
    setUser(null);
  }, []);

  const value: AuthState = useMemo(
    () => ({ user, token, isAuthenticated: !!user, login, logout }),
    [user, token, login, logout],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
};
import { createContext } from "react";
import type { User } from "@/types/user";

export interface AuthState {
  user: User | null;
  token: string | null;
  isAuthenticated: boolean;
  login: (userId: string) => void;
  logout: () => void;
}

export const AuthContext = createContext<AuthState | undefined>(undefined);
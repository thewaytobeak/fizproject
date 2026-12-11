import { createContext, useContext, useMemo, useState, type ReactNode } from "react";

import { loadTokens, saveTokens } from "../api/client";
import type { Role, TokenPair } from "../types";

interface AuthState {
  tokens: TokenPair | null;
  role: Role | null;
  userId: number | null;
  login: (tokens: TokenPair) => void;
  logout: () => void;
}

const AuthContext = createContext<AuthState | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [tokens, setTokens] = useState<TokenPair | null>(() => loadTokens());
  const value = useMemo<AuthState>(
    () => ({
      tokens,
      role: tokens?.role ?? null,
      userId: tokens?.user_id ?? null,
      login: (pair) => {
        saveTokens(pair);
        setTokens(pair);
      },
      logout: () => {
        saveTokens(null);
        setTokens(null);
      },
    }),
    [tokens],
  );
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthState {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth outside AuthProvider");
  return ctx;
}

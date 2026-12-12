import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from "react";
import { api, setUnauthorizedHandler, tokenStore, type TokenResponse, type User } from "./api";

interface AuthState {
  user: User | null;
  /** True until the saved token has been checked at start-up. */
  loading: boolean;
  signIn: (response: TokenResponse) => Promise<void>;
  signOut: () => Promise<void>;
  /** Sign out on every device: the server ends all of this account's sessions. */
  signOutEverywhere: () => Promise<void>;
  refresh: () => Promise<void>;
  can: (capability: string) => boolean;
}

const AuthContext = createContext<AuthState | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [loading, setLoading] = useState(true);

  const signOut = useCallback(async () => {
    await tokenStore.clear();
    setUser(null);
  }, []);

  const refresh = useCallback(async () => {
    setUser(await api.me());
  }, []);

  const signIn = useCallback(
    async (response: TokenResponse) => {
      await tokenStore.set(response.access_token);
      setUser(response.user);
      // The sign-in answer has no capabilities: read them (role, verification, features) at once.
      refresh().catch(() => {});
    },
    [refresh],
  );

  const signOutEverywhere = useCallback(async () => {
    await api.logout().catch(() => {});
    await signOut();
  }, [signOut]);

  const can = useCallback((capability: string) => !!user?.capabilities?.includes(capability), [user]);

  useEffect(() => {
    setUnauthorizedHandler(() => void signOut());
    tokenStore
      .load()
      .then((saved) => (saved ? api.me().then(setUser) : undefined))
      // A token the server refuses is dropped; a network error keeps it for the next launch.
      .catch(() => setUser(null))
      .finally(() => setLoading(false));
  }, [signOut]);

  const value = useMemo(
    () => ({ user, loading, signIn, signOut, signOutEverywhere, refresh, can }),
    [user, loading, signIn, signOut, signOutEverywhere, refresh, can],
  );
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthState {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth outside AuthProvider");
  return ctx;
}

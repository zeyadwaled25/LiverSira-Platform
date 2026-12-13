import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from "react";
import { api, setUnauthorizedHandler, tokenStore, type TokenResponse, type User } from "./api";

interface AuthState {
  user: User | null;
  loading: boolean;
  /** `remember`: keep the sign-in after the browser is closed (default yes). */
  signIn: (response: TokenResponse, remember?: boolean) => void;
  signOut: () => void;
  /** Sign out on every device: the server ends all of this account's sessions. */
  signOutEverywhere: () => Promise<void>;
  refresh: () => Promise<void>;
  can: (capability: string) => boolean;
}

const AuthContext = createContext<AuthState | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [loading, setLoading] = useState(() => tokenStore.get() !== null);

  const signOut = useCallback(() => {
    tokenStore.clear();
    setUser(null);
  }, []);

  const refresh = useCallback(async () => {
    setUser(await api.me());
  }, []);

  const signIn = useCallback(
    (response: TokenResponse, remember = true) => {
      tokenStore.set(response.access_token, remember);
      setUser(response.user);
      // The sign-in answer has no capabilities: read them (role, verification, features) at once.
      refresh().catch(() => {});
    },
    [refresh],
  );

  const signOutEverywhere = useCallback(async () => {
    await api.logout().catch(() => {});
    signOut();
  }, [signOut]);

  const can = useCallback((capability: string) => !!user?.capabilities?.includes(capability), [user]);

  useEffect(() => {
    setUnauthorizedHandler(signOut);
    if (!tokenStore.get()) return;
    api
      .me()
      .then(setUser)
      .catch(signOut)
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

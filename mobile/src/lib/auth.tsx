import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from "react";
import { api, setUnauthorizedHandler, tokenStore, type TokenResponse, type User } from "./api";
import { isUnreachable, offlineCache } from "./offline";

const ME = "me";

interface AuthState {
  user: User | null;
  /** True until the saved token has been checked at start-up. */
  loading: boolean;
  /** `remember`: keep the sign-in on this phone after the app is closed (default yes). */
  signIn: (response: TokenResponse, remember?: boolean) => Promise<void>;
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

  // Signing out also deletes the screens saved for offline use: they belong to this account.
  const signOut = useCallback(async () => {
    await tokenStore.clear();
    await offlineCache.clear();
    setUser(null);
  }, []);

  const refresh = useCallback(async () => {
    const me = await api.me();
    void offlineCache.write(ME, me);
    setUser(me);
  }, []);

  const signIn = useCallback(
    async (response: TokenResponse, remember = true) => {
      await offlineCache.clear();
      await tokenStore.set(response.access_token, remember);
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
    (async () => {
      const saved = await tokenStore.load();
      if (!saved) {
        await offlineCache.clear(); // Nobody was remembered: no one's saved screens stay behind.
        return;
      }
      try {
        await refresh();
      } catch (e) {
        // Offline, or the Space is waking up: open with the account saved last time (offline mode).
        // A token the server refuses (401) signs out through the handler above.
        if (isUnreachable(e)) setUser((await offlineCache.read<User>(ME))?.data ?? null);
      }
    })()
      .catch(() => setUser(null))
      .finally(() => setLoading(false));
  }, [signOut, refresh]);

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

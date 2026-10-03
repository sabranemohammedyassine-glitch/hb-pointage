import { useQueryClient } from "@tanstack/react-query";
import { createContext, useCallback, useEffect, useMemo, useRef, useState } from "react";

import { api, setAccessToken, setRefreshHandler, unwrap, type Schemas } from "../api/client";

export type Me = Schemas["MeOut"];
export type Role = "SUPER_ADMIN" | "COMPANY_ADMIN" | "HR" | "MANAGER";

export interface AuthState {
  me: Me | null;
  /** True until the initial silent refresh has completed. */
  loading: boolean;
  login: (email: string, password: string) => Promise<Me>;
  logout: () => Promise<void>;
  hasRole: (...roles: Role[]) => boolean;
}

export const AuthContext = createContext<AuthState | null>(null);

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [me, setMe] = useState<Me | null>(null);
  const [loading, setLoading] = useState(true);
  const queryClient = useQueryClient();
  const inflight = useRef<Promise<string | null> | null>(null);

  /** Uses the httpOnly refresh cookie; concurrent callers share one request. */
  const refresh = useCallback(() => {
    inflight.current ??= api
      .POST("/api/v1/auth/refresh", { body: {} })
      .then(({ data }) => {
        setAccessToken(data?.access_token ?? null);
        setMe(data?.me ?? null);
        return data?.access_token ?? null;
      })
      .catch(() => null)
      .finally(() => {
        inflight.current = null;
      });
    return inflight.current;
  }, []);

  useEffect(() => {
    setRefreshHandler(refresh);
    refresh().finally(() => setLoading(false));
    return () => setRefreshHandler(null);
  }, [refresh]);

  const login = useCallback(async (email: string, password: string) => {
    const data = await unwrap(api.POST("/api/v1/auth/login", { body: { email, password } }));
    setAccessToken(data.access_token);
    setMe(data.me);
    return data.me;
  }, []);

  const logout = useCallback(async () => {
    await api.POST("/api/v1/auth/logout", { body: {} }).catch(() => undefined);
    setAccessToken(null);
    setMe(null);
    queryClient.clear();
  }, [queryClient]);

  const hasRole = useCallback(
    (...roles: Role[]) => !!me && me.roles.some((r) => roles.includes(r as Role)),
    [me],
  );

  const value = useMemo(
    () => ({ me, loading, login, logout, hasRole }),
    [me, loading, login, logout, hasRole],
  );
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

/** Authentication state: user in memory, refresh via HttpOnly cookie (see client.ts). */
import { useCallback, useEffect, useMemo, useState } from "react";
import type { ReactNode } from "react";
import {
  setSessionExpiredHandler,
  tokenStore,
  tryRefresh,
} from "@/lib/api/client";
import { authService } from "@/lib/api/services";
import type { User, UserRole } from "@/lib/api/types";
import { AuthContext, type AuthState } from "./session";

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [status, setStatus] = useState<AuthState["status"]>("loading");

  useEffect(() => {
    let cancelled = false;
    async function bootstrap() {
      if (!tokenStore.access() && !(await tryRefresh())) {
        if (cancelled) return;
        setStatus("anonymous");
        return;
      }
      try {
        const me = await authService.me();
        if (!cancelled) {
          setUser(me);
          setStatus("authenticated");
        }
      } catch {
        tokenStore.clear();
        if (!cancelled) setStatus("anonymous");
      }
    }
    void bootstrap();
    setSessionExpiredHandler(() => {
      setUser(null);
      setStatus("anonymous");
    });
    return () => {
      cancelled = true;
    };
  }, []);

  const login = useCallback(async (email: string, password: string) => {
    const payload = await authService.login({ email, password });
    tokenStore.save(payload.tokens);
    setUser(payload.user);
    setStatus("authenticated");
  }, []);

  const register = useCallback(
    async (email: string, password: string, fullName: string) => {
      const payload = await authService.register({
        email,
        password,
        full_name: fullName,
      });
      tokenStore.save(payload.tokens);
      setUser(payload.user);
      setStatus("authenticated");
    },
    [],
  );

  const logout = useCallback(async () => {
    try {
      await authService.logout();
    } finally {
      tokenStore.clear();
      setUser(null);
      setStatus("anonymous");
    }
  }, []);

  const logoutAll = useCallback(async () => {
    try {
      await authService.logoutAll();
    } finally {
      tokenStore.clear();
      setUser(null);
      setStatus("anonymous");
    }
  }, []);

  const hasRole = useCallback(
    (...roles: UserRole[]) => user !== null && roles.includes(user.role),
    [user],
  );

  const value = useMemo(
    () => ({ user, status, login, register, logout, logoutAll, hasRole }),
    [user, status, login, register, logout, logoutAll, hasRole],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

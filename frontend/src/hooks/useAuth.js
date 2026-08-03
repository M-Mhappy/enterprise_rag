import { useEffect, useMemo, useState } from "react";
import { login as loginRequest, me } from "../lib/api.js";

const STORAGE_KEY = "enterprise_copilot_auth";

function readStoredAuth() {
  try {
    const value = localStorage.getItem(STORAGE_KEY);
    return value ? JSON.parse(value) : null;
  } catch {
    return null;
  }
}

export function useAuth() {
  const [auth, setAuth] = useState(readStoredAuth);
  const [checking, setChecking] = useState(Boolean(auth?.access_token));

  useEffect(() => {
    let alive = true;
    async function verify() {
      if (!auth?.access_token) {
        setChecking(false);
        return;
      }
      try {
        const user = await me(auth.access_token);
        if (alive) {
          setAuth((current) => ({ ...current, user }));
        }
      } catch {
        localStorage.removeItem(STORAGE_KEY);
        if (alive) {
          setAuth(null);
        }
      } finally {
        if (alive) {
          setChecking(false);
        }
      }
    }
    verify();
    return () => {
      alive = false;
    };
  }, []);

  const actions = useMemo(
    () => ({
      async login(email, password) {
        const result = await loginRequest(email, password);
        const next = {
          access_token: result.access_token,
          token_type: result.token_type,
          user: {
            id: result.user_id,
            email,
            role: result.role,
          },
        };
        localStorage.setItem(STORAGE_KEY, JSON.stringify(next));
        setAuth(next);
        return next;
      },
      logout() {
        localStorage.removeItem(STORAGE_KEY);
        setAuth(null);
      },
    }),
    [],
  );

  return {
    token: auth?.access_token || "",
    user: auth?.user || null,
    role: auth?.user?.role || "",
    checking,
    isAuthenticated: Boolean(auth?.access_token),
    ...actions,
  };
}

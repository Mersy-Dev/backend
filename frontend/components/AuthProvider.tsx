"use client";

import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from "react";
import type { LoginIn, UserOut } from "@/types/verification";
import {
  ApiError,
  getMe,
  login as loginRequest,
  logout as logoutRequest,
} from "@/services/api";

interface AuthContextValue {
  user: UserOut | null;
  loading: boolean;
  error: unknown | null;
  login: (input: LoginIn) => Promise<void>;
  logout: () => Promise<void>;
  clearUser: () => void;
  refreshUser: () => Promise<void>;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<UserOut | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<unknown | null>(null);

  const refreshUser = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      setUser(await getMe());
    } catch (requestError: unknown) {
      if (requestError instanceof ApiError && requestError.status === 401) {
        setUser(null);
        return;
      }
      setError(requestError);
      throw requestError;
    } finally {
      setLoading(false);
    }
  }, []);

  const login = useCallback(
    async (input: LoginIn) => {
      setError(null);
      try {
        await loginRequest(input);
        await refreshUser();
      } catch (requestError: unknown) {
        setError(requestError);
        throw requestError;
      }
    },
    [refreshUser],
  );

  const logout = useCallback(async () => {
    setError(null);
    try {
      await logoutRequest();
      setUser(null);
    } catch (requestError: unknown) {
      setError(requestError);
      throw requestError;
    }
  }, []);

  const clearUser = useCallback(() => {
    setUser(null);
    setError(null);
  }, []);

  useEffect(() => {
    const handleUnauthorized = () => {
      setUser(null);
    };
    window.addEventListener("verifai:unauthorized", handleUnauthorized);
    return () => {
      window.removeEventListener("verifai:unauthorized", handleUnauthorized);
    };
  }, []);

  useEffect(() => {
    let active = true;
    void Promise.resolve()
      .then(async () => {
        if (active) {
          await refreshUser();
        }
      })
      .catch((requestError: unknown) => {
        if (active) {
          setError(requestError);
        }
      });
    return () => {
      active = false;
    };
  }, [refreshUser]);

  const value = useMemo(
    () => ({ user, loading, error, login, logout, clearUser, refreshUser }),
    [user, loading, error, login, logout, clearUser, refreshUser],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthContextValue {
  const context = useContext(AuthContext);
  if (!context) {
    throw new Error("useAuth must be used within an AuthProvider.");
  }
  return context;
}

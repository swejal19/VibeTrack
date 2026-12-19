import React, { createContext, useContext, useState, useEffect, useCallback } from "react";

const AuthContext = createContext(null);

const AUTH_STORAGE_KEYS = ["token", "user"];
const SESSION_MOOD_KEYS = ["detectedEmotion", "detectedImage"];
const AUTH_ROUTES = new Set(["/login", "/signup", "/forgot-password", "/reset-password"]);

export const parseValidUser = (rawUser) => {
  if (!rawUser) return null;
  let parsed = rawUser;
  if (typeof rawUser === "string") {
    try {
      parsed = JSON.parse(rawUser);
    } catch {
      return null;
    }
  }
  if (!parsed || typeof parsed !== "object") return null;
  if (
    parsed.id === undefined ||
    parsed.id === null ||
    String(parsed.id).trim() === "" ||
    Number.isNaN(Number(parsed.id))
  ) {
    return null;
  }
  return parsed;
};

export const sanitizeUserData = (user) => {
  const valid = parseValidUser(user);
  if (!valid) return null;
  const safe = {
    id: valid.id,
    name: valid.name || "",
    email: valid.email || "",
  };
  if (valid.profile_photo) {
    safe.profile_photo = valid.profile_photo;
  }
  return safe;
};

const readStoredAuth = () => {
  const token = localStorage.getItem("token");
  const rawUser = localStorage.getItem("user");

  if (!token || !rawUser) {
    if (token || rawUser) {
      AUTH_STORAGE_KEYS.forEach((key) => localStorage.removeItem(key));
    }
    return { token: null, user: null };
  }

  const parsedUser = parseValidUser(rawUser);
  if (!parsedUser) {
    AUTH_STORAGE_KEYS.forEach((key) => localStorage.removeItem(key));
    return { token: null, user: null };
  }

  return { token, user: parsedUser };
};

export const getSafeRedirectPath = (state, fallback = "/vibetrack") => {
  const from = state?.from;
  if (!from || typeof from.pathname !== "string") return fallback;

  const pathname = from.pathname.trim();
  if (!pathname.startsWith("/") || pathname.startsWith("//")) return fallback;
  if (AUTH_ROUTES.has(pathname)) return fallback;

  const search = typeof from.search === "string" ? from.search : "";
  const hash = typeof from.hash === "string" ? from.hash : "";
  return `${pathname}${search}${hash}`;
};

export function AuthProvider({ children }) {
  const [auth, setAuth] = useState(() => readStoredAuth());
  const isInitialized = true;

  const clearAuth = useCallback(() => {
    AUTH_STORAGE_KEYS.forEach((key) => localStorage.removeItem(key));
    setAuth({ token: null, user: null });
  }, []);

  const logout = useCallback(() => {
    AUTH_STORAGE_KEYS.forEach((key) => localStorage.removeItem(key));
    SESSION_MOOD_KEYS.forEach((key) => localStorage.removeItem(key));
    sessionStorage.setItem("freshLogin", "1");
    setAuth({ token: null, user: null });
  }, []);

  const login = useCallback((nextToken, nextUser) => {
    const safeUser = sanitizeUserData(nextUser);
    if (!nextToken || !safeUser) return false;

    localStorage.setItem("token", nextToken);
    localStorage.setItem("user", JSON.stringify(safeUser));
    sessionStorage.removeItem("freshLogin");
    setAuth({ token: nextToken, user: safeUser });
    return true;
  }, []);

  const updateUser = useCallback((nextUser) => {
    const safeUser = sanitizeUserData(nextUser);
    if (!safeUser) return;
    localStorage.setItem("user", JSON.stringify(safeUser));
    setAuth((prev) => ({ ...prev, user: safeUser }));
  }, []);

  useEffect(() => {
    const handleStorage = (e) => {
      if (e.key === null || e.key === "token" || e.key === "user") {
        setAuth(readStoredAuth());
      }
    };
    window.addEventListener("storage", handleStorage);
    return () => window.removeEventListener("storage", handleStorage);
  }, []);

  const value = {
    token: auth.token,
    user: auth.user,
    isAuthenticated: Boolean(auth.token && auth.user),
    isInitialized,
    login,
    logout,
    clearAuth,
    updateUser,
  };

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) {
    throw new Error("useAuth must be used within an AuthProvider");
  }
  return ctx;
}


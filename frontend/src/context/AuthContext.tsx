"use client";

import { createContext, useContext, useMemo, useSyncExternalStore, ReactNode } from "react";
import { User } from "../types";

const USER_KEY = "user";
const TOKEN_KEY = "token";

interface AuthContextType {
  /** The logged-in user, or null. */
  user: User | null;
  /** False on the server and during the first render, true once the browser storage has been read. */
  ready: boolean;
  login: (userData: User, token: string) => void;
  logout: () => void;
}

const AuthContext = createContext<AuthContextType | undefined>(undefined);

// The session lives in localStorage (the same place apiClient reads the token from).
// useSyncExternalStore reads it without an effect, and keeps every tab in step.
const listeners = new Set<() => void>();

function subscribe(onChange: () => void) {
  listeners.add(onChange);
  window.addEventListener("storage", onChange);
  return () => {
    listeners.delete(onChange);
    window.removeEventListener("storage", onChange);
  };
}

function notify() {
  listeners.forEach((listener) => listener());
}

function readStoredUser(): string | null {
  try {
    return localStorage.getItem(USER_KEY);
  } catch {
    return null;
  }
}

function parseUser(raw: string | null): User | null {
  if (!raw) return null;
  try {
    return JSON.parse(raw) as User;
  } catch {
    return null;
  }
}

const noSubscription = () => () => {};

export function AuthProvider({ children }: { children: ReactNode }) {
  const rawUser = useSyncExternalStore(subscribe, readStoredUser, () => null);
  const ready = useSyncExternalStore(noSubscription, () => true, () => false);

  const value = useMemo<AuthContextType>(
    () => ({
      user: parseUser(rawUser),
      ready,
      login: (userData, token) => {
        localStorage.setItem(TOKEN_KEY, token);
        localStorage.setItem(USER_KEY, JSON.stringify(userData));
        notify();
      },
      logout: () => {
        localStorage.removeItem(TOKEN_KEY);
        localStorage.removeItem(USER_KEY);
        notify();
      },
    }),
    [rawUser, ready]
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth() {
  const context = useContext(AuthContext);
  // Each component reads "hydrated" itself. While React is still matching a part of the
  // page to the HTML from the server, this is false, so that part shows the logged-out
  // view the server sent; right after, it shows the real user. Without it, a part that
  // hydrates late (inside Suspense) would see the user too early and not match.
  const hydrated = useSyncExternalStore(noSubscription, () => true, () => false);
  if (!context) throw new Error("useAuth must be used inside AuthProvider");
  return hydrated ? context : { ...context, user: null, ready: false };
}

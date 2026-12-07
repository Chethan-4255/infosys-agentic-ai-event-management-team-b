"use client";

import { useEffect, useState } from "react";
import { DATA_CHANGED } from "../services/apiClient";

interface LoadState<T> {
  data: T | null;
  loading: boolean;
  error: string | null;
}

/**
 * Run an async loader when the page opens (and again whenever `key` changes).
 * Pages use this for every service call, so loading and error handling look the same everywhere.
 * It also loads again when something on the site changed the data, for example the assistant
 * creating an event or registering the visitor.
 */
export function useLoad<T>(key: string, load: () => Promise<T>): LoadState<T> & { reload: () => void } {
  const [state, setState] = useState<LoadState<T>>({ data: null, loading: true, error: null });
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    let active = true;
    load()
      .then((data) => {
        if (active) setState({ data, loading: false, error: null });
      })
      .catch((error: unknown) => {
        const message = error instanceof Error ? error.message : "Something went wrong.";
        if (active) setState((previous) => ({ data: previous.data, loading: false, error: message }));
      });
    return () => {
      active = false;
    };
    // The loader is a new function on every render; `key` says when it really changed.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [key, attempt]);

  useEffect(() => {
    const again = () => setAttempt((n) => n + 1);
    window.addEventListener(DATA_CHANGED, again);
    return () => window.removeEventListener(DATA_CHANGED, again);
  }, []);

  return { ...state, reload: () => setAttempt((n) => n + 1) };
}

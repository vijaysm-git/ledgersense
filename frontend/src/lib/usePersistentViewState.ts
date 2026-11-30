"use client";

import { useCallback, useEffect, useRef, useState } from "react";

type ViewState = Record<string, string>;

export function usePersistentViewState<T extends ViewState>(
  scope: string,
  defaults: T,
): [T, (key: keyof T, value: string) => void, boolean] {
  const defaultsRef = useRef(defaults);
  const [state, setState] = useState<T>(defaultsRef.current);
  const [ready, setReady] = useState(false);
  const storageKey = `ledgersense:view:${scope}`;

  const restore = useCallback(() => {
    const fallback = defaultsRef.current;
    let stored: Partial<T> = {};
    try {
      const raw = window.localStorage.getItem(storageKey);
      if (raw) stored = JSON.parse(raw) as Partial<T>;
    } catch (error) {
      console.warn(`Could not restore saved view state for ${scope}.`, error);
    }
    const params = new URLSearchParams(window.location.search);
    const restored = { ...fallback };
    for (const key of Object.keys(fallback) as (keyof T)[]) {
      const fromUrl = params.get(String(key));
      const fromStorage = stored[key];
      if (fromUrl !== null) restored[key] = fromUrl as T[keyof T];
      else if (typeof fromStorage === "string") Object.assign(restored, { [key]: fromStorage });
    }
    setState(restored);
    setReady(true);
  }, [scope, storageKey]);

  useEffect(() => {
    restore();
    window.addEventListener("popstate", restore);
    return () => window.removeEventListener("popstate", restore);
  }, [restore]);

  useEffect(() => {
    if (!ready) return;
    try {
      window.localStorage.setItem(storageKey, JSON.stringify(state));
    } catch (error) {
      console.warn(`Could not save view state for ${scope}.`, error);
    }
    const params = new URLSearchParams(window.location.search);
    for (const [key, value] of Object.entries(state)) {
      if (value) params.set(key, value);
      else params.delete(key);
    }
    const query = params.toString();
    const url = `${window.location.pathname}${query ? `?${query}` : ""}${window.location.hash}`;
    window.history.replaceState(window.history.state, "", url);
  }, [ready, scope, state, storageKey]);

  const update = useCallback((key: keyof T, value: string) => {
    setState((current) => ({ ...current, [key]: value }));
  }, []);

  return [state, update, ready];
}

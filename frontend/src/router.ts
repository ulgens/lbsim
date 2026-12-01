import { useCallback, useEffect, useState } from "react";

/**
 * Minimal History-API-based routing. It exposes the current `location.pathname`
 * and a `navigate` function that pushes a new entry and syncs React state.
 * Browser back/forward is handled through the `popstate` event.
 *
 * Route shapes handled by the app:
 *   - "/"                        -> Dashboard
 *   - "/history"                 -> History (list of runs)
 *   - "/history/<run-id>"        -> History with one run selected
 */
export function usePath() {
  const [path, setPath] = useState(() => window.location.pathname);

  useEffect(() => {
    const onPopState = () => setPath(window.location.pathname);
    window.addEventListener("popstate", onPopState);
    return () => window.removeEventListener("popstate", onPopState);
  }, []);

  const navigate = useCallback((to: string) => {
    if (to === window.location.pathname) return;
    window.history.pushState(null, "", to);
    setPath(window.location.pathname);
  }, []);

  return { path, navigate };
}

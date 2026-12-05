"use client";

import React, {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useState,
} from "react";
import { fetchBackendHealth, getApiBaseUrl } from "@/lib/api-client";
import type { BackendConnectionState } from "@/types/api";

interface BackendHealthContextValue extends BackendConnectionState {
  apiBaseUrl: string;
  refresh: () => Promise<void>;
}

const BackendHealthContext = createContext<BackendHealthContextValue | null>(
  null
);

export function BackendHealthProvider({
  children,
}: {
  children: React.ReactNode;
}) {
  const apiBaseUrl = getApiBaseUrl();
  const [state, setState] = useState<BackendConnectionState>({
    phase: "loading",
    data: null,
    error: null,
    lastCheckedAt: null,
  });

  useEffect(() => {
    const controller = new AbortController();

    fetchBackendHealth(controller.signal)
      .then((data) => {
        if (controller.signal.aborted) {
          return;
        }
        setState({
          phase: "connected",
          data,
          error: null,
          lastCheckedAt: new Date().toLocaleTimeString(),
        });
      })
      .catch((err: unknown) => {
        if (controller.signal.aborted) {
          return;
        }
        const message =
          err instanceof Error ? err.message : "Failed to reach backend";
        setState({
          phase: "error",
          data: null,
          error: message,
          lastCheckedAt: new Date().toLocaleTimeString(),
        });
      });

    return () => controller.abort();
  }, []);

  const refresh = useCallback(async () => {
    setState((prev) => ({
      ...prev,
      phase: "loading",
      error: null,
    }));

    try {
      const data = await fetchBackendHealth();
      setState({
        phase: "connected",
        data,
        error: null,
        lastCheckedAt: new Date().toLocaleTimeString(),
      });
    } catch (err) {
      const message =
        err instanceof Error ? err.message : "Failed to reach backend";
      setState({
        phase: "error",
        data: null,
        error: message,
        lastCheckedAt: new Date().toLocaleTimeString(),
      });
    }
  }, []);

  return (
    <BackendHealthContext.Provider
      value={{
        ...state,
        apiBaseUrl,
        refresh,
      }}
    >
      {children}
    </BackendHealthContext.Provider>
  );
}

export function useBackendHealth(): BackendHealthContextValue {
  const ctx = useContext(BackendHealthContext);
  if (!ctx) {
    throw new Error(
      "useBackendHealth must be used inside BackendHealthProvider"
    );
  }
  return ctx;
}

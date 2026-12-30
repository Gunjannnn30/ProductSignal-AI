"use client";

import React, { createContext, useCallback, useContext, useEffect, useState } from "react";
import { usePathname, useRouter } from "next/navigation";
import {
  apiRequest,
  getStoredWorkspaceId,
  setActiveWorkspaceId,
  setCsrfToken,
} from "@/lib/api";
import { MeResponse, User, Workspace } from "@/types";

interface ToastItem {
  id: number;
  kind: "success" | "error" | "info";
  message: string;
}

interface AppContextValue {
  user: User | null;
  workspaces: Workspace[];
  activeWorkspace: Workspace | null;
  setWorkspace: (id: string) => void;
  aiInfo: {
    provider: string;
    model: string;
    embeddingModel: string;
    langfuseEnabled: boolean;
    databaseDialect: string;
  } | null;
  loadingAuth: boolean;
  refreshMe: () => Promise<void>;
  logout: () => Promise<void>;
  toast: (message: string, kind?: "success" | "error" | "info") => void;
  themeMode: "light" | "dark";
  toggleThemeMode: () => void;
}

const AppContext = createContext<AppContextValue | undefined>(undefined);

const PUBLIC_PATHS = new Set(["/login", "/register"]);

export function AppProvider({ children }: { children: React.ReactNode }) {
  const router = useRouter();
  const pathname = usePathname();
  const [user, setUser] = useState<User | null>(null);
  const [workspaces, setWorkspaces] = useState<Workspace[]>([]);
  const [activeWsId, setActiveWsId] = useState<string | null>(null);
  const [aiInfo, setAiInfo] = useState<AppContextValue["aiInfo"]>(null);
  const [loadingAuth, setLoadingAuth] = useState(true);
  const [toasts, setToasts] = useState<ToastItem[]>([]);
  const [themeMode, setThemeMode] = useState<"light" | "dark">("light");

  useEffect(() => {
    const saved = typeof window !== "undefined" ? localStorage.getItem("ps_theme") : null;
    if (saved === "dark") {
      setThemeMode("dark");
      document.documentElement.classList.add("dark");
    }
  }, []);

  const toggleThemeMode = useCallback(() => {
    setThemeMode((prev) => {
      const next = prev === "light" ? "dark" : "light";
      document.documentElement.classList.toggle("dark", next === "dark");
      localStorage.setItem("ps_theme", next);
      return next;
    });
  }, []);

  const toast = useCallback((message: string, kind: "success" | "error" | "info" = "success") => {
    const id = Date.now() + Math.floor(Math.random() * 1000);
    setToasts((prev) => [...prev, { id, kind, message }]);
    setTimeout(() => {
      setToasts((prev) => prev.filter((t) => t.id !== id));
    }, 4200);
  }, []);

  const refreshMe = useCallback(async () => {
    try {
      const data = await apiRequest<MeResponse>("/auth/me", { skipWorkspace: true });
      setUser(data.user);
      setWorkspaces(data.workspaces);
      setCsrfToken(data.csrf_token);
      setAiInfo({
        provider: data.ai_provider,
        model: data.ai_model,
        embeddingModel: data.embedding_model,
        langfuseEnabled: data.langfuse_enabled,
        databaseDialect: data.database_dialect,
      });

      const stored = getStoredWorkspaceId();
      const validStored = data.workspaces.find((w) => w.id === stored);
      const chosen = validStored ? validStored.id : data.workspaces[0]?.id || null;
      setActiveWsId(chosen);
      setActiveWorkspaceId(chosen);
    } catch {
      setUser(null);
      setWorkspaces([]);
      setActiveWsId(null);
      setCsrfToken(null);
      if (!PUBLIC_PATHS.has(pathname)) {
        router.replace("/login");
      }
    } finally {
      setLoadingAuth(false);
    }
  }, [pathname, router]);

  useEffect(() => {
    if (PUBLIC_PATHS.has(pathname)) {
      setLoadingAuth(false);
      return;
    }
    refreshMe();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const setWorkspace = useCallback((id: string) => {
    setActiveWsId(id);
    setActiveWorkspaceId(id);
  }, []);

  const logout = useCallback(async () => {
    try {
      await apiRequest("/auth/logout", { method: "POST", skipWorkspace: true });
    } catch {
      // clear client state regardless
    }
    setUser(null);
    setWorkspaces([]);
    setActiveWsId(null);
    setActiveWorkspaceId(null);
    setCsrfToken(null);
    router.replace("/login");
  }, [router]);

  const activeWorkspace = workspaces.find((w) => w.id === activeWsId) || workspaces[0] || null;

  return (
    <AppContext.Provider
      value={{
        user,
        workspaces,
        activeWorkspace,
        setWorkspace,
        aiInfo,
        loadingAuth,
        refreshMe,
        logout,
        toast,
        themeMode,
        toggleThemeMode,
      }}
    >
      {children}
      {/* Toast container */}
      <div
        aria-live="polite"
        className="fixed bottom-4 right-4 z-50 flex flex-col gap-2 max-w-sm w-full pointer-events-none px-4 sm:px-0"
      >
        {toasts.map((t) => (
          <div
            key={t.id}
            className={`pointer-events-auto rounded-lg border px-4 py-3 text-sm font-medium shadow-lg transition-all ${
              t.kind === "error"
                ? "bg-red-50 border-red-200 text-red-900 dark:bg-red-950 dark:border-red-800 dark:text-red-100"
                : t.kind === "info"
                ? "bg-slate-900 border-slate-700 text-white"
                : "bg-teal-50 border-teal-200 text-teal-900 dark:bg-teal-950 dark:border-teal-800 dark:text-teal-100"
            }`}
          >
            {t.message}
          </div>
        ))}
      </div>
    </AppContext.Provider>
  );
}

export function useApp() {
  const ctx = useContext(AppContext);
  if (!ctx) throw new Error("useApp must be used inside AppProvider");
  return ctx;
}

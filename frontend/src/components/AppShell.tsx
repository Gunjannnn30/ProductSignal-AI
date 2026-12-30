"use client";

import React, { useState } from "react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import {
  Activity,
  BarChart3,
  Calculator,
  FileText,
  Layers,
  LayoutDashboard,
  Lightbulb,
  LogOut,
  Map,
  Menu,
  MessageSquareText,
  Moon,
  Search,
  Settings,
  Sparkles,
  Sun,
  X,
} from "lucide-react";
import { useApp } from "@/components/AppContext";
import { Badge } from "@/components/UI";

const NAV_ITEMS = [
  { href: "/", label: "Overview", icon: LayoutDashboard },
  { href: "/feedback", label: "Feedback", icon: MessageSquareText },
  { href: "/themes", label: "Themes", icon: Layers },
  { href: "/insights", label: "Insights", icon: Lightbulb },
  { href: "/prioritization", label: "Prioritization", icon: Calculator },
  { href: "/prds", label: "PRDs", icon: FileText },
  { href: "/roadmap", label: "Roadmap", icon: Map },
  { href: "/analytics", label: "Analytics", icon: BarChart3 },
  { href: "/ai-ops", label: "AI Operations", icon: Activity },
  { href: "/settings", label: "Settings", icon: Settings },
];

export function AppShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const router = useRouter();
  const {
    user,
    workspaces,
    activeWorkspace,
    setWorkspace,
    aiInfo,
    loadingAuth,
    logout,
    themeMode,
    toggleThemeMode,
  } = useApp();
  const [mobileOpen, setMobileOpen] = useState(false);
  const [quickSearch, setQuickSearch] = useState("");

  if (loadingAuth) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-[var(--bg-canvas)]">
        <div className="flex flex-col items-center gap-3">
          <div className="h-8 w-8 animate-spin rounded-full border-2 border-teal-600 border-t-transparent" />
          <p className="text-sm text-slate-500">Loading ProductSignal AI...</p>
        </div>
      </div>
    );
  }

  if (!user) return null;

  const isDemoMode =
    aiInfo?.provider === "demo" || activeWorkspace?.ai_provider_override === "demo";

  const handleQuickSearch = (e: React.FormEvent) => {
    e.preventDefault();
    if (!quickSearch.trim()) return;
    router.push(`/feedback?search=${encodeURIComponent(quickSearch.trim())}`);
  };

  const sidebarContent = (
    <div className="flex h-full flex-col bg-[#0F172A] text-slate-200">
      <div className="flex h-16 items-center justify-between px-5 border-b border-slate-800">
        <Link href="/" className="flex items-center gap-2.5">
          <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-teal-500/20 border border-teal-400/30 text-teal-300">
            <Sparkles className="h-4 w-4" />
          </div>
          <div>
            <div className="text-sm font-semibold tracking-tight text-white">ProductSignal AI</div>
            <div className="text-[11px] text-slate-400">Product Intelligence</div>
          </div>
        </Link>
        <button
          onClick={() => setMobileOpen(false)}
          className="lg:hidden rounded-md p-1 text-slate-400 hover:text-white"
          aria-label="Close navigation menu"
        >
          <X className="h-5 w-5" />
        </button>
      </div>

      <nav className="flex-1 overflow-y-auto px-3 py-4 space-y-0.5" aria-label="Primary">
        {NAV_ITEMS.map(({ href, label, icon: Icon }) => {
          const active = href === "/" ? pathname === "/" : pathname.startsWith(href);
          return (
            <Link
              key={href}
              href={href}
              onClick={() => setMobileOpen(false)}
              className={`flex items-center gap-3 rounded-lg px-3 py-2 text-sm font-medium transition-colors ${
                active
                  ? "bg-teal-500/15 text-teal-300 border border-teal-500/25"
                  : "text-slate-300 hover:bg-slate-800/80 hover:text-white border border-transparent"
              }`}
            >
              <Icon className="h-4 w-4 shrink-0" />
              <span>{label}</span>
            </Link>
          );
        })}
      </nav>

      <div className="border-t border-slate-800 p-4 space-y-3">
        {isDemoMode && (
          <div className="rounded-lg border border-amber-500/30 bg-amber-500/10 px-3 py-2 text-xs text-amber-200">
            <div className="font-semibold">Demo AI Mode Active</div>
            <div className="mt-0.5 text-[11px] text-amber-100/80">
              Deterministic local outputs — no paid API key required.
            </div>
          </div>
        )}
        <div className="flex items-center justify-between text-xs text-slate-400">
          <span className="truncate max-w-[160px]" title={user.email}>
            {user.full_name}
          </span>
          <button
            onClick={logout}
            className="inline-flex items-center gap-1 rounded px-2 py-1 text-slate-300 hover:bg-slate-800 hover:text-white"
            title="Sign out"
          >
            <LogOut className="h-3.5 w-3.5" />
            <span>Exit</span>
          </button>
        </div>
      </div>
    </div>
  );

  return (
    <div className="min-h-screen flex bg-[var(--bg-canvas)]">
      {/* Desktop sidebar */}
      <aside className="hidden lg:fixed lg:inset-y-0 lg:flex lg:w-64 lg:flex-col z-30">
        {sidebarContent}
      </aside>

      {/* Mobile drawer */}
      {mobileOpen && (
        <div className="fixed inset-0 z-40 lg:hidden flex">
          <div
            className="fixed inset-0 bg-slate-950/60"
            onClick={() => setMobileOpen(false)}
            aria-hidden="true"
          />
          <aside className="relative flex w-64 max-w-[80vw] flex-col z-50">{sidebarContent}</aside>
        </div>
      )}

      {/* Main area */}
      <div className="flex flex-1 flex-col lg:pl-64 min-w-0">
        <header className="sticky top-0 z-20 flex h-16 items-center justify-between gap-3 border-b border-[var(--border-subtle)] bg-[var(--bg-surface)]/95 px-4 sm:px-6 backdrop-blur">
          <div className="flex items-center gap-3 min-w-0">
            <button
              onClick={() => setMobileOpen(true)}
              className="lg:hidden rounded-md p-2 text-slate-600 hover:bg-slate-100 dark:text-slate-300 dark:hover:bg-slate-800"
              aria-label="Open navigation menu"
            >
              <Menu className="h-5 w-5" />
            </button>
            <label className="sr-only" htmlFor="workspace-select">
              Select workspace
            </label>
            <select
              id="workspace-select"
              value={activeWorkspace?.id || ""}
              onChange={(e) => setWorkspace(e.target.value)}
              className="ps-input max-w-[165px] sm:max-w-[220px] truncate px-2.5 sm:px-3 py-1.5 text-sm font-medium"
            >
              {workspaces.map((ws) => (
                <option key={ws.id} value={ws.id}>
                  {ws.name}
                </option>
              ))}
            </select>
            {activeWorkspace?.is_demo && (
              <span className="hidden sm:inline-flex">
                <Badge tone="amber">Synthetic Demo</Badge>
              </span>
            )}
          </div>

          <div className="flex items-center gap-2 sm:gap-3">
            <form onSubmit={handleQuickSearch} className="hidden md:flex items-center relative">
              <Search className="h-4 w-4 text-slate-400 absolute left-2.5 pointer-events-none" />
              <input
                type="search"
                value={quickSearch}
                onChange={(e) => setQuickSearch(e.target.value)}
                placeholder="Search feedback..."
                aria-label="Search feedback"
                className="ps-input w-56 pl-8 pr-3 py-1.5 text-sm"
              />
            </form>
            <button
              onClick={toggleThemeMode}
              className="rounded-lg border border-[var(--border-subtle)] p-2 text-slate-600 hover:bg-slate-100 dark:text-slate-300 dark:hover:bg-slate-800"
              aria-label={`Switch to ${themeMode === "light" ? "dark" : "light"} theme`}
            >
              {themeMode === "light" ? <Moon className="h-4 w-4" /> : <Sun className="h-4 w-4" />}
            </button>
          </div>
        </header>

        <main className="flex-1 p-4 sm:p-6 lg:p-8 max-w-[1440px] w-full mx-auto min-w-0">
          {children}
        </main>
      </div>
    </div>
  );
}

"use client";

import React, { useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { Sparkles } from "lucide-react";
import { apiRequest, setActiveWorkspaceId, setCsrfToken } from "@/lib/api";
import { useApp } from "@/components/AppContext";
import { ErrorBanner } from "@/components/UI";
import { User, Workspace } from "@/types";

interface AuthPayload {
  user: User;
  workspaces: Workspace[];
  csrf_token: string;
}

export default function LoginPage() {
  const router = useRouter();
  const { refreshMe, toast } = useApp();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const submitLogin = async (loginEmail: string, loginPassword: string) => {
    setLoading(true);
    setError(null);
    try {
      const data = await apiRequest<AuthPayload>("/auth/login", {
        method: "POST",
        skipWorkspace: true,
        body: JSON.stringify({ email: loginEmail, password: loginPassword }),
      });
      setCsrfToken(data.csrf_token);
      if (data.workspaces[0]?.id) setActiveWorkspaceId(data.workspaces[0].id);
      await refreshMe();
      toast("Signed in successfully.");
      router.replace("/");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to sign in.");
    } finally {
      setLoading(false);
    }
  };

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    submitLogin(email, password);
  };

  const fillDemo = () => {
    setEmail("demo@productsignal.local");
    setPassword("DemoPassword123!");
  };

  return (
    <div className="min-h-screen flex items-center justify-center bg-[#0F172A] px-4 py-12">
      <div className="w-full max-w-md rounded-2xl border border-slate-800 bg-white p-8 shadow-2xl dark:bg-slate-900 dark:border-slate-700">
        <div className="flex items-center gap-2.5 mb-6">
          <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-teal-600 text-white">
            <Sparkles className="h-5 w-5" />
          </div>
          <div>
            <h1 className="text-xl font-semibold text-slate-900 dark:text-white">
              ProductSignal AI
            </h1>
            <p className="text-xs text-slate-500 dark:text-slate-400">
              Evidence-backed product intelligence
            </p>
          </div>
        </div>

        <h2 className="text-lg font-semibold text-slate-900 dark:text-slate-100">
          Sign in to your workspace
        </h2>
        <p className="mt-1 text-sm text-slate-500 dark:text-slate-400">
          Turn customer feedback into insights, PRDs, and roadmaps.
        </p>

        {error && (
          <div className="mt-4">
            <ErrorBanner message={error} />
          </div>
        )}

        <form onSubmit={handleSubmit} className="mt-5 space-y-4">
          <div>
            <label htmlFor="email" className="block text-sm font-medium text-slate-700 dark:text-slate-200 mb-1">
              Work email
            </label>
            <input
              id="email"
              type="email"
              required
              autoComplete="email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="you@company.com"
              className="ps-input w-full px-3 py-2 text-sm"
            />
          </div>
          <div>
            <label htmlFor="password" className="block text-sm font-medium text-slate-700 dark:text-slate-200 mb-1">
              Password
            </label>
            <input
              id="password"
              type="password"
              required
              autoComplete="current-password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder="••••••••"
              className="ps-input w-full px-3 py-2 text-sm"
            />
          </div>
          <button
            type="submit"
            disabled={loading}
            className="ps-btn-primary w-full py-2.5 text-sm"
          >
            {loading ? "Signing in..." : "Sign in"}
          </button>
        </form>

        {process.env.NEXT_PUBLIC_DEMO_MODE_HINT !== "false" ? (
          <div className="mt-5 rounded-xl border border-amber-200 bg-amber-50/80 p-3.5 text-xs text-amber-900 dark:border-amber-800 dark:bg-amber-950/40 dark:text-amber-100">
            <div className="font-semibold">Local Synthetic Demo Account</div>
            <div className="mt-1 font-mono text-[11px]">
              demo@productsignal.local / DemoPassword123!
            </div>
            <button
              type="button"
              onClick={fillDemo}
              className="mt-2 font-medium text-teal-700 hover:underline dark:text-teal-300"
            >
              Fill demo credentials
            </button>
          </div>
        ) : (
          <div className="mt-5 rounded-xl border border-teal-200 bg-teal-50/70 p-3.5 text-xs text-teal-900 dark:border-teal-800 dark:bg-teal-950/40 dark:text-teal-100">
            Create your own isolated workspace below to explore ProductSignal AI safely without shared credentials.
          </div>
        )}

        <p className="mt-6 text-center text-sm text-slate-500 dark:text-slate-400">
          New to ProductSignal AI?{" "}
          <Link href="/register" className="font-medium text-teal-600 hover:underline">
            Create an account
          </Link>
        </p>
      </div>
    </div>
  );
}

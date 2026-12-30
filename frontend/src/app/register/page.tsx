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

export default function RegisterPage() {
  const router = useRouter();
  const { refreshMe, toast } = useApp();
  const [fullName, setFullName] = useState("");
  const [workspaceName, setWorkspaceName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoading(true);
    setError(null);
    try {
      const data = await apiRequest<AuthPayload>("/auth/register", {
        method: "POST",
        skipWorkspace: true,
        body: JSON.stringify({
          full_name: fullName,
          workspace_name: workspaceName || "My Product Workspace",
          email,
          password,
        }),
      });
      setCsrfToken(data.csrf_token);
      if (data.workspaces[0]?.id) setActiveWorkspaceId(data.workspaces[0].id);
      await refreshMe();
      toast("Account created!");
      router.replace("/");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Registration failed.");
    } finally {
      setLoading(false);
    }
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
            <p className="text-xs text-slate-500 dark:text-slate-400">Create your team workspace</p>
          </div>
        </div>

        {error && (
          <div className="mb-4">
            <ErrorBanner message={error} />
          </div>
        )}

        <form onSubmit={handleSubmit} className="space-y-4">
          <div>
            <label htmlFor="full_name" className="block text-sm font-medium mb-1">
              Full name
            </label>
            <input
              id="full_name"
              required
              minLength={2}
              value={fullName}
              onChange={(e) => setFullName(e.target.value)}
              placeholder="Alex Rivera"
              className="ps-input w-full px-3 py-2 text-sm"
            />
          </div>
          <div>
            <label htmlFor="workspace_name" className="block text-sm font-medium mb-1">
              Workspace name
            </label>
            <input
              id="workspace_name"
              required
              minLength={2}
              value={workspaceName}
              onChange={(e) => setWorkspaceName(e.target.value)}
              placeholder="Acme Product Team"
              className="ps-input w-full px-3 py-2 text-sm"
            />
          </div>
          <div>
            <label htmlFor="reg_email" className="block text-sm font-medium mb-1">
              Work email
            </label>
            <input
              id="reg_email"
              type="email"
              required
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="alex@company.com"
              className="ps-input w-full px-3 py-2 text-sm"
            />
          </div>
          <div>
            <label htmlFor="reg_password" className="block text-sm font-medium mb-1">
              Password (min 8 chars)
            </label>
            <input
              id="reg_password"
              type="password"
              required
              minLength={8}
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder="••••••••"
              className="ps-input w-full px-3 py-2 text-sm"
            />
          </div>
          <button type="submit" disabled={loading} className="ps-btn-primary w-full py-2.5 text-sm">
            {loading ? "Creating workspace..." : "Create workspace"}
          </button>
        </form>

        <p className="mt-6 text-center text-sm text-slate-500 dark:text-slate-400">
          Already have an account?{" "}
          <Link href="/login" className="font-medium text-teal-600 hover:underline">
            Sign in
          </Link>
        </p>
      </div>
    </div>
  );
}

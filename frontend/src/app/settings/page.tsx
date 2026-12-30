"use client";

import React, { useEffect, useState } from "react";
import { Plus, Shield, Trash2 } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { useApp } from "@/components/AppContext";
import { Badge, ConfirmDialog, PageHeader } from "@/components/UI";
import { apiRequest } from "@/lib/api";
import { WorkspaceMember } from "@/types";

export default function SettingsPage() {
  const { activeWorkspace, aiInfo, refreshMe, setWorkspace, toast } = useApp();
  const [members, setMembers] = useState<WorkspaceMember[]>([]);
  const [newWsName, setNewWsName] = useState("");
  const [newWsDesc, setNewWsDesc] = useState("");
  const [memberEmail, setMemberEmail] = useState("");
  const [memberRole, setMemberRole] = useState<"member" | "admin" | "viewer">("member");
  const [confirmDelete, setConfirmDelete] = useState(false);

  const loadMembers = async () => {
    if (!activeWorkspace) return;
    try {
      const m = await apiRequest<WorkspaceMember[]>(`/workspaces/${activeWorkspace.id}/members`, {
        skipWorkspace: true,
      });
      setMembers(m);
    } catch {
      // ignore
    }
  };

  useEffect(() => {
    loadMembers();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [activeWorkspace?.id]);

  const handleCreateWorkspace = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      const ws = await apiRequest<{ id: string }>("/workspaces", {
        method: "POST",
        skipWorkspace: true,
        body: JSON.stringify({ name: newWsName, description: newWsDesc }),
      });
      toast("Workspace created.");
      setNewWsName("");
      setNewWsDesc("");
      await refreshMe();
      setWorkspace(ws.id);
    } catch (err) {
      toast(err instanceof Error ? err.message : "Could not create workspace.", "error");
    }
  };

  const handleToggleExternalAi = async () => {
    if (!activeWorkspace) return;
    try {
      await apiRequest(`/workspaces/${activeWorkspace.id}`, {
        method: "PATCH",
        skipWorkspace: true,
        body: JSON.stringify({ allow_external_ai: !activeWorkspace.allow_external_ai }),
      });
      toast("Updated external AI authorization.");
      await refreshMe();
    } catch (err) {
      toast(err instanceof Error ? err.message : "Update failed.", "error");
    }
  };

  const handleAddMember = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!activeWorkspace) return;
    try {
      await apiRequest(`/workspaces/${activeWorkspace.id}/members`, {
        method: "POST",
        skipWorkspace: true,
        body: JSON.stringify({ email: memberEmail, role: memberRole }),
      });
      toast("Member added.");
      setMemberEmail("");
      loadMembers();
    } catch (err) {
      toast(err instanceof Error ? err.message : "Could not add member.", "error");
    }
  };

  const handleDeleteWorkspaceData = async () => {
    if (!activeWorkspace) return;
    try {
      await apiRequest(`/workspaces/${activeWorkspace.id}/data`, {
        method: "DELETE",
        params: { confirm: true },
        skipWorkspace: true,
      });
      toast("All workspace product data deleted.");
      setConfirmDelete(false);
    } catch (err) {
      toast(err instanceof Error ? err.message : "Delete failed.", "error");
    }
  };

  return (
    <AppShell>
      <PageHeader
        title="Workspace Settings"
        description="Manage workspaces, member access, AI provider privacy controls, and data deletion."
      />

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="ps-card p-5 space-y-4">
          <h2 className="text-base font-semibold">AI Provider & Environment Status</h2>
          <div className="text-sm space-y-2">
            <div className="flex justify-between">
              <span className="text-slate-500">Active AI Provider</span>
              <Badge tone={aiInfo?.provider === "demo" ? "amber" : "emerald"}>
                {aiInfo?.provider || "unknown"}
              </Badge>
            </div>
            <div className="flex justify-between">
              <span className="text-slate-500">Model</span>
              <code className="text-xs">{aiInfo?.model}</code>
            </div>
            <div className="flex justify-between">
              <span className="text-slate-500">Embedding Model</span>
              <code className="text-xs">{aiInfo?.embeddingModel}</code>
            </div>
            <div className="flex justify-between">
              <span className="text-slate-500">Database Engine</span>
              <code className="text-xs">{aiInfo?.databaseDialect}</code>
            </div>
            <div className="flex justify-between">
              <span className="text-slate-500">Langfuse Observability</span>
              <Badge tone={aiInfo?.langfuseEnabled ? "emerald" : "neutral"}>
                {aiInfo?.langfuseEnabled ? "Enabled" : "Not configured"}
              </Badge>
            </div>
          </div>

          <div className="border-t border-[var(--border-subtle)] pt-4 flex items-start justify-between gap-3">
            <div>
              <div className="text-sm font-medium flex items-center gap-1.5">
                <Shield className="h-4 w-4 text-teal-600" />
                Authorize external AI provider
              </div>
              <p className="text-xs text-slate-500 mt-0.5">
                Required before sending private customer feedback to external LLM APIs (e.g., OpenAI).
              </p>
            </div>
            <button onClick={handleToggleExternalAi} className="ps-btn-secondary px-3 py-1.5 text-xs shrink-0">
              {activeWorkspace?.allow_external_ai ? "Revoke" : "Authorize"}
            </button>
          </div>
        </div>

        <div className="ps-card p-5 space-y-4">
          <h2 className="text-base font-semibold">Create New Workspace</h2>
          <form onSubmit={handleCreateWorkspace} className="space-y-3">
            <input
              required
              minLength={2}
              value={newWsName}
              onChange={(e) => setNewWsName(e.target.value)}
              placeholder="Workspace name"
              className="ps-input w-full px-3 py-2 text-sm"
            />
            <input
              value={newWsDesc}
              onChange={(e) => setNewWsDesc(e.target.value)}
              placeholder="Short description"
              className="ps-input w-full px-3 py-2 text-sm"
            />
            <button type="submit" className="ps-btn-primary px-4 py-2 text-sm inline-flex items-center gap-1.5">
              <Plus className="h-4 w-4" /> Create workspace
            </button>
          </form>
        </div>

        <div className="ps-card p-5 space-y-4">
          <h2 className="text-base font-semibold">Workspace Members</h2>
          <ul className="space-y-2 text-sm">
            {members.map((m) => (
              <li key={m.id} className="flex items-center justify-between border-b border-[var(--border-subtle)] pb-2">
                <div>
                  <div className="font-medium">{m.full_name}</div>
                  <div className="text-xs text-slate-500">{m.email}</div>
                </div>
                <Badge tone="blue">{m.role}</Badge>
              </li>
            ))}
          </ul>
          <form onSubmit={handleAddMember} className="flex flex-wrap gap-2 pt-2">
            <input
              type="email"
              required
              value={memberEmail}
              onChange={(e) => setMemberEmail(e.target.value)}
              placeholder="teammate@company.com"
              className="ps-input flex-1 min-w-[180px] px-3 py-1.5 text-sm"
            />
            <select value={memberRole} onChange={(e) => setMemberRole(e.target.value as "member" | "admin" | "viewer")} className="ps-input px-2.5 py-1.5 text-sm">
              <option value="member">member</option>
              <option value="admin">admin</option>
              <option value="viewer">viewer</option>
            </select>
            <button type="submit" className="ps-btn-secondary px-3 py-1.5 text-sm">Add</button>
          </form>
        </div>

        <div className="ps-card p-5 border-rose-200 dark:border-rose-900 space-y-3">
          <h2 className="text-base font-semibold text-rose-700 dark:text-rose-400">
            Data Deletion (Danger Zone)
          </h2>
          <p className="text-xs text-slate-600 dark:text-slate-300">
            Permanently deletes all feedback, themes, insights, feature proposals, PRDs, roadmap
            items, and AI traces in <strong>{activeWorkspace?.name}</strong>.
          </p>
          <button
            onClick={() => setConfirmDelete(true)}
            className="inline-flex items-center gap-1.5 rounded-lg bg-rose-600 px-4 py-2 text-sm font-medium text-white hover:bg-rose-700"
          >
            <Trash2 className="h-4 w-4" /> Delete workspace data
          </button>
        </div>
      </div>

      <ConfirmDialog
        open={confirmDelete}
        title="Delete ALL workspace data?"
        description="This action cannot be undone. All feedback, classifications, themes, insights, PRDs, and roadmap items inside this workspace will be permanently removed."
        confirmLabel="Yes, delete everything"
        destructive
        onConfirm={handleDeleteWorkspaceData}
        onCancel={() => setConfirmDelete(false)}
      />
    </AppShell>
  );
}

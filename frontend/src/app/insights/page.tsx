"use client";

import React, { useEffect, useState } from "react";
import { Check, Edit3, Sparkles, X, XCircle } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { useApp } from "@/components/AppContext";
import {
  Badge,
  EmptyState,
  ErrorBanner,
  PageHeader,
  SkeletonCard,
} from "@/components/UI";
import { apiRequest } from "@/lib/api";
import { InsightItem } from "@/types";

export default function InsightsPage() {
  const { activeWorkspace, toast } = useApp();
  const [insights, setInsights] = useState<InsightItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [generating, setGenerating] = useState(false);
  const [statusFilter, setStatusFilter] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [editing, setEditing] = useState<InsightItem | null>(null);
  const [editTitle, setEditTitle] = useState("");
  const [editProblem, setEditProblem] = useState("");
  const [editSuggestion, setEditSuggestion] = useState("");

  const load = async () => {
    if (!activeWorkspace) return;
    setLoading(true);
    setError(null);
    try {
      const res = await apiRequest<InsightItem[]>("/insights", {
        params: statusFilter ? { status: statusFilter } : undefined,
      });
      setInsights(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load insights.");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [activeWorkspace?.id, statusFilter]);

  const handleGenerate = async () => {
    setGenerating(true);
    try {
      const res = await apiRequest<InsightItem[]>("/insights/generate", {
        method: "POST",
        body: JSON.stringify({}),
      });
      setInsights(res);
      toast(`Generated/refreshed insights (${res.length} total).`);
    } catch (err) {
      toast(err instanceof Error ? err.message : "Generation failed.", "error");
    } finally {
      setGenerating(false);
    }
  };

  const handleReview = async (id: string, action: "approve" | "reject") => {
    try {
      await apiRequest(`/insights/${id}/${action}`, {
        method: "POST",
        body: JSON.stringify({
          review_note: action === "approve" ? "Approved by PM review." : "Rejected during PM review.",
        }),
      });
      toast(`Insight ${action === "approve" ? "approved" : "rejected"}.`);
      load();
    } catch (err) {
      toast(err instanceof Error ? err.message : "Action failed.", "error");
    }
  };

  const handleSaveEdit = async () => {
    if (!editing) return;
    try {
      await apiRequest(`/insights/${editing.id}`, {
        method: "PATCH",
        body: JSON.stringify({
          title: editTitle,
          problem_statement: editProblem,
          ai_suggestion: editSuggestion,
        }),
      });
      toast("Insight updated.");
      setEditing(null);
      load();
    } catch (err) {
      toast(err instanceof Error ? err.message : "Save failed.", "error");
    }
  };

  return (
    <AppShell>
      <PageHeader
        title="Product Insights"
        description="Evidence-backed problem summaries separating observed facts from AI suggestions. Human review required."
        actions={
          <>
            <select
              value={statusFilter}
              onChange={(e) => setStatusFilter(e.target.value)}
              className="ps-input px-3 py-2 text-sm"
              aria-label="Filter insights by status"
            >
              <option value="">All statuses</option>
              <option value="pending">Pending</option>
              <option value="approved">Approved</option>
              <option value="rejected">Rejected</option>
            </select>
            <button
              onClick={handleGenerate}
              disabled={generating}
              className="ps-btn-primary px-3.5 py-2 text-sm inline-flex items-center gap-1.5"
            >
              <Sparkles className="h-4 w-4" />
              {generating ? "Generating..." : "Generate from themes"}
            </button>
          </>
        }
      />

      {error && <div className="mb-4"><ErrorBanner message={error} onRetry={load} /></div>}

      {loading ? (
        <div className="space-y-4">
          <SkeletonCard className="h-44" />
          <SkeletonCard className="h-44" />
        </div>
      ) : insights.length === 0 ? (
        <EmptyState
          title="No insights yet"
          description="Cluster feedback into themes first, then click Generate from themes."
        />
      ) : (
        <div className="space-y-4">
          {insights.map((ins) => (
            <div key={ins.id} className="ps-card p-5 space-y-4">
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div>
                  <h3 className="text-lg font-semibold">{ins.title}</h3>
                  <div className="mt-1.5 flex flex-wrap gap-2">
                    <Badge tone={ins.status === "approved" ? "emerald" : ins.status === "rejected" ? "red" : "amber"}>
                      {ins.status}
                    </Badge>
                    <Badge tone="teal">{ins.evidence_count} supporting items</Badge>
                    <Badge tone={ins.confidence_label === "needs_review" ? "purple" : "blue"}>
                      Confidence: {ins.confidence_label}
                    </Badge>
                    {ins.is_demo_output && <Badge tone="amber">Demo AI</Badge>}
                  </div>
                </div>
                <div className="flex flex-wrap gap-2">
                  <button
                    onClick={() => {
                      setEditing(ins);
                      setEditTitle(ins.title);
                      setEditProblem(ins.problem_statement);
                      setEditSuggestion(ins.ai_suggestion);
                    }}
                    className="ps-btn-secondary px-3 py-1.5 text-xs inline-flex items-center gap-1"
                  >
                    <Edit3 className="h-3.5 w-3.5" /> Edit
                  </button>
                  {ins.status !== "approved" && (
                    <button
                      onClick={() => handleReview(ins.id, "approve")}
                      className="ps-btn-primary px-3 py-1.5 text-xs inline-flex items-center gap-1"
                    >
                      <Check className="h-3.5 w-3.5" /> Approve
                    </button>
                  )}
                  {ins.status !== "rejected" && (
                    <button
                      onClick={() => handleReview(ins.id, "reject")}
                      className="rounded-lg border border-rose-200 bg-rose-50 px-3 py-1.5 text-xs font-medium text-rose-700 hover:bg-rose-100 inline-flex items-center gap-1 dark:border-rose-800 dark:bg-rose-950/50 dark:text-rose-200"
                    >
                      <XCircle className="h-3.5 w-3.5" /> Reject
                    </button>
                  )}
                </div>
              </div>

              <p className="text-sm text-slate-700 dark:text-slate-200">{ins.problem_statement}</p>

              <div className="grid grid-cols-1 md:grid-cols-2 gap-4 text-xs">
                <div className="rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-subtle)] p-3.5">
                  <div className="font-semibold uppercase text-slate-500 mb-1.5">
                    Observed Facts (Verified Data)
                  </div>
                  <p className="whitespace-pre-line text-slate-700 dark:text-slate-200 leading-relaxed">
                    {ins.observed_facts}
                  </p>
                  <div className="mt-2 text-slate-500">
                    Affected segment: <strong>{ins.affected_segment}</strong>
                  </div>
                </div>
                <div className="rounded-lg border border-teal-200 bg-teal-50/50 p-3.5 dark:border-teal-800 dark:bg-teal-950/30">
                  <div className="font-semibold uppercase text-teal-800 dark:text-teal-300 mb-1.5">
                    AI Suggested Next Step (Review Required)
                  </div>
                  <p className="text-slate-700 dark:text-slate-200 leading-relaxed">
                    {ins.ai_suggestion}
                  </p>
                </div>
              </div>

              {ins.evidence_items.length > 0 && (
                <div className="border-t border-[var(--border-subtle)] pt-3">
                  <div className="text-xs font-medium text-slate-500 mb-2">
                    Linked Feedback Evidence ({ins.evidence_items.length})
                  </div>
                  <div className="grid grid-cols-1 md:grid-cols-2 gap-2">
                    {ins.evidence_items.slice(0, 4).map((ev) => (
                      <div key={ev.id} className="rounded-md border border-[var(--border-subtle)] p-2 text-xs text-slate-600 dark:text-slate-300">
                        “{ev.excerpt}”
                        <div className="mt-1 text-[11px] text-slate-400">
                          {ev.source || "Feedback"} · <code>{ev.feedback_id.slice(0, 8)}</code>
                        </div>
                      </div>
                    ))}
                  </div>
                </div>
              )}
            </div>
          ))}
        </div>
      )}

      {editing && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4" role="dialog" aria-modal="true">
          <div className="ps-card w-full max-w-lg p-6 shadow-xl space-y-4">
            <div className="flex justify-between items-center">
              <h3 className="text-lg font-semibold">Edit Insight</h3>
              <button onClick={() => setEditing(null)} aria-label="Close"><X className="h-5 w-5" /></button>
            </div>
            <div>
              <label className="block text-xs font-medium mb-1">Title</label>
              <input value={editTitle} onChange={(e) => setEditTitle(e.target.value)} className="ps-input w-full px-3 py-2 text-sm" />
            </div>
            <div>
              <label className="block text-xs font-medium mb-1">Problem statement</label>
              <textarea rows={3} value={editProblem} onChange={(e) => setEditProblem(e.target.value)} className="ps-input w-full p-2.5 text-sm" />
            </div>
            <div>
              <label className="block text-xs font-medium mb-1">Suggested next step</label>
              <textarea rows={3} value={editSuggestion} onChange={(e) => setEditSuggestion(e.target.value)} className="ps-input w-full p-2.5 text-sm" />
            </div>
            <div className="flex justify-end gap-2">
              <button onClick={() => setEditing(null)} className="ps-btn-secondary px-4 py-2 text-sm">Cancel</button>
              <button onClick={handleSaveEdit} className="ps-btn-primary px-4 py-2 text-sm">Save changes</button>
            </div>
          </div>
        </div>
      )}
    </AppShell>
  );
}

"use client";

import React, { useEffect, useState } from "react";
import { ArrowLeft, ArrowRight, Plus, Trash2, X } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { useApp } from "@/components/AppContext";
import { Badge, ConfirmDialog, ErrorBanner, PageHeader, SkeletonCard } from "@/components/UI";
import { apiRequest } from "@/lib/api";
import { FeatureProposal, InsightItem, RoadmapItem } from "@/types";

const STAGES: Array<{ id: "now" | "next" | "later"; label: string; desc: string }> = [
  { id: "now", label: "Now", desc: "Active execution & highest-urgency priorities" },
  { id: "next", label: "Next", desc: "Validated opportunities queued next" },
  { id: "later", label: "Later", desc: "Discovery & future horizon bets" },
];

export default function RoadmapPage() {
  const { activeWorkspace, toast } = useApp();
  const [items, setItems] = useState<RoadmapItem[]>([]);
  const [features, setFeatures] = useState<FeatureProposal[]>([]);
  const [insights, setInsights] = useState<InsightItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [dragId, setDragId] = useState<string | null>(null);

  const [showNew, setShowNew] = useState(false);
  const [title, setTitle] = useState("");
  const [desc, setDesc] = useState("");
  const [stage, setStage] = useState<"now" | "next" | "later">("next");
  const [owner, setOwner] = useState("Product Team");
  const [period, setPeriod] = useState("Q1 2027");
  const [deps, setDeps] = useState("");
  const [rationale, setRationale] = useState("");
  const [featureId, setFeatureId] = useState("");
  const [insightId, setInsightId] = useState("");
  const [deleteTarget, setDeleteTarget] = useState<RoadmapItem | null>(null);

  const load = async () => {
    if (!activeWorkspace) return;
    setLoading(true);
    setError(null);
    try {
      const [r, f, i] = await Promise.all([
        apiRequest<RoadmapItem[]>("/roadmap"),
        apiRequest<FeatureProposal[]>("/features"),
        apiRequest<InsightItem[]>("/insights"),
      ]);
      setItems(r);
      setFeatures(f);
      setInsights(i);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load roadmap.");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [activeWorkspace?.id]);

  const moveStage = async (itemId: string, targetStage: "now" | "next" | "later") => {
    try {
      const updated = await apiRequest<RoadmapItem>(`/roadmap/${itemId}`, {
        method: "PATCH",
        body: JSON.stringify({ stage: targetStage }),
      });
      setItems((prev) => prev.map((it) => (it.id === itemId ? updated : it)));
      toast(`Moved to ${targetStage.toUpperCase()}.`);
    } catch (err) {
      toast(err instanceof Error ? err.message : "Move failed.", "error");
    }
  };

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await apiRequest("/roadmap", {
        method: "POST",
        body: JSON.stringify({
          title,
          description: desc,
          stage,
          owner,
          target_period: period,
          dependencies: deps,
          rationale,
          feature_id: featureId || null,
          insight_id: insightId || null,
        }),
      });
      toast("Added item to roadmap.");
      setTitle("");
      setDesc("");
      setDeps("");
      setRationale("");
      setShowNew(false);
      load();
    } catch (err) {
      toast(err instanceof Error ? err.message : "Create failed.", "error");
    }
  };

  const handleDelete = async () => {
    if (!deleteTarget) return;
    try {
      await apiRequest(`/roadmap/${deleteTarget.id}`, { method: "DELETE" });
      toast("Removed from roadmap.");
      setDeleteTarget(null);
      load();
    } catch (err) {
      toast(err instanceof Error ? err.message : "Delete failed.", "error");
    }
  };

  return (
    <AppShell>
      <PageHeader
        title="Product Roadmap"
        description="Now / Next / Later horizon board with drag-and-drop and accessible keyboard stage controls."
        actions={
          <button
            onClick={() => setShowNew(true)}
            className="ps-btn-primary px-3.5 py-2 text-sm inline-flex items-center gap-1.5"
          >
            <Plus className="h-4 w-4" /> Add roadmap item
          </button>
        }
      />

      {error && <div className="mb-4"><ErrorBanner message={error} onRetry={load} /></div>}

      {loading ? (
        <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
          <SkeletonCard className="h-80" />
          <SkeletonCard className="h-80" />
          <SkeletonCard className="h-80" />
        </div>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-3 gap-5">
          {STAGES.map((col, colIdx) => {
            const colItems = items.filter((it) => it.stage === col.id);
            return (
              <div
                key={col.id}
                onDragOver={(e) => e.preventDefault()}
                onDrop={() => {
                  if (dragId) {
                    moveStage(dragId, col.id);
                    setDragId(null);
                  }
                }}
                className="rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-subtle)]/70 p-4 flex flex-col gap-3 min-h-[380px]"
              >
                <div className="flex items-center justify-between">
                  <div>
                    <h2 className="text-base font-semibold">{col.label}</h2>
                    <p className="text-xs text-slate-500">{col.desc}</p>
                  </div>
                  <Badge tone={col.id === "now" ? "teal" : col.id === "next" ? "blue" : "neutral"}>
                    {colItems.length}
                  </Badge>
                </div>

                {colItems.length === 0 ? (
                  <div className="flex-1 rounded-lg border border-dashed border-slate-300 dark:border-slate-700 flex items-center justify-center p-4 text-xs text-slate-400">
                    Drop an item here
                  </div>
                ) : (
                  <div className="space-y-3">
                    {colItems.map((it) => (
                      <div
                        key={it.id}
                        draggable
                        onDragStart={() => setDragId(it.id)}
                        className="ps-card p-4 space-y-2.5 cursor-grab active:cursor-grabbing shadow-sm"
                      >
                        <div className="flex items-start justify-between gap-2">
                          <h3 className="text-sm font-semibold leading-snug">{it.title}</h3>
                          <button
                            onClick={() => setDeleteTarget(it)}
                            className="text-slate-400 hover:text-rose-600 p-0.5"
                            aria-label={`Remove ${it.title}`}
                          >
                            <Trash2 className="h-3.5 w-3.5" />
                          </button>
                        </div>
                        {it.description && (
                          <p className="text-xs text-slate-600 dark:text-slate-300 line-clamp-2">
                            {it.description}
                          </p>
                        )}
                        <div className="flex flex-wrap gap-1.5">
                          {it.priority_score !== null && (
                            <Badge tone="teal">RICE {it.priority_score.toFixed(0)}</Badge>
                          )}
                          <Badge tone="blue">{it.target_period}</Badge>
                          <Badge>{it.status}</Badge>
                        </div>
                        <div className="text-[11px] text-slate-500 space-y-0.5">
                          <div><strong>Owner:</strong> {it.owner}</div>
                          {it.dependencies && <div><strong>Deps:</strong> {it.dependencies}</div>}
                          {it.rationale && <div><strong>Rationale:</strong> {it.rationale}</div>}
                        </div>
                        <div className="flex items-center justify-between border-t border-[var(--border-subtle)] pt-2">
                          <button
                            disabled={colIdx === 0}
                            onClick={() => moveStage(it.id, STAGES[colIdx - 1].id)}
                            className="ps-btn-secondary px-2 py-1 text-[11px] inline-flex items-center gap-1 disabled:opacity-30"
                            aria-label={`Move ${it.title} left`}
                          >
                            <ArrowLeft className="h-3 w-3" /> Prev
                          </button>
                          <button
                            disabled={colIdx === STAGES.length - 1}
                            onClick={() => moveStage(it.id, STAGES[colIdx + 1].id)}
                            className="ps-btn-secondary px-2 py-1 text-[11px] inline-flex items-center gap-1 disabled:opacity-30"
                            aria-label={`Move ${it.title} right`}
                          >
                            Next <ArrowRight className="h-3 w-3" />
                          </button>
                        </div>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            );
          })}
        </div>
      )}

      {showNew && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4" role="dialog" aria-modal="true">
          <div className="ps-card w-full max-w-lg max-h-[85vh] overflow-y-auto p-6 shadow-xl">
            <div className="flex justify-between items-center mb-4">
              <h3 className="text-lg font-semibold">Add Roadmap Item</h3>
              <button onClick={() => setShowNew(false)} aria-label="Close"><X className="h-5 w-5" /></button>
            </div>
            <form onSubmit={handleCreate} className="space-y-3">
              <input required minLength={3} value={title} onChange={(e) => setTitle(e.target.value)} placeholder="Feature title" className="ps-input w-full px-3 py-2 text-sm" />
              <textarea rows={2} value={desc} onChange={(e) => setDesc(e.target.value)} placeholder="Short description" className="ps-input w-full p-2.5 text-sm" />
              <div className="grid grid-cols-2 gap-3">
                <select value={stage} onChange={(e) => setStage(e.target.value as "now" | "next" | "later")} className="ps-input px-3 py-2 text-sm">
                  <option value="now">Now</option>
                  <option value="next">Next</option>
                  <option value="later">Later</option>
                </select>
                <input value={period} onChange={(e) => setPeriod(e.target.value)} placeholder="Target period (e.g. Q1 2027)" className="ps-input px-3 py-2 text-sm" />
              </div>
              <div className="grid grid-cols-2 gap-3">
                <input value={owner} onChange={(e) => setOwner(e.target.value)} placeholder="Owner" className="ps-input px-3 py-2 text-sm" />
                <input value={deps} onChange={(e) => setDeps(e.target.value)} placeholder="Dependencies" className="ps-input px-3 py-2 text-sm" />
              </div>
              <select value={featureId} onChange={(e) => setFeatureId(e.target.value)} className="ps-input w-full px-3 py-2 text-sm">
                <option value="">Link feature proposal (optional)</option>
                {features.map((f) => <option key={f.id} value={f.id}>{f.title}</option>)}
              </select>
              <select value={insightId} onChange={(e) => setInsightId(e.target.value)} className="ps-input w-full px-3 py-2 text-sm">
                <option value="">Link insight (optional)</option>
                {insights.map((i) => <option key={i.id} value={i.id}>{i.title}</option>)}
              </select>
              <textarea rows={2} value={rationale} onChange={(e) => setRationale(e.target.value)} placeholder="Decision rationale" className="ps-input w-full p-2.5 text-sm" />
              <div className="flex justify-end gap-2 pt-2">
                <button type="button" onClick={() => setShowNew(false)} className="ps-btn-secondary px-4 py-2 text-sm">Cancel</button>
                <button type="submit" className="ps-btn-primary px-4 py-2 text-sm">Add to roadmap</button>
              </div>
            </form>
          </div>
        </div>
      )}

      <ConfirmDialog
        open={Boolean(deleteTarget)}
        title="Remove roadmap item?"
        description="This deletes the item from the roadmap board. Linked insights and feature proposals remain intact."
        confirmLabel="Remove"
        destructive
        onConfirm={handleDelete}
        onCancel={() => setDeleteTarget(null)}
      />
    </AppShell>
  );
}

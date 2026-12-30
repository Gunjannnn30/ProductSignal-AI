"use client";

import React, { useEffect, useState } from "react";
import { Check, Download, FileText, History, Save, Sparkles, X } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { useApp } from "@/components/AppContext";
import { Badge, EmptyState, ErrorBanner, PageHeader, SkeletonCard } from "@/components/UI";
import { API_BASE_URL, apiRequest, formatDate, getStoredWorkspaceId } from "@/lib/api";
import { FeatureProposal, InsightItem, PRD_SECTIONS, PRDItem, PRDVersion } from "@/types";

export default function PRDsPage() {
  const { activeWorkspace, toast } = useApp();
  const [prds, setPrds] = useState<PRDItem[]>([]);
  const [insights, setInsights] = useState<InsightItem[]>([]);
  const [features, setFeatures] = useState<FeatureProposal[]>([]);
  const [selected, setSelected] = useState<PRDItem | null>(null);
  const [draftTitle, setDraftTitle] = useState("");
  const [draftSections, setDraftSections] = useState<Record<string, string>>({});
  const [changeSummary, setChangeSummary] = useState("");
  const [versions, setVersions] = useState<PRDVersion[]>([]);
  const [showVersions, setShowVersions] = useState(false);

  const [showGenerate, setShowGenerate] = useState(false);
  const [genInsightId, setGenInsightId] = useState("");
  const [genFeatureId, setGenFeatureId] = useState("");
  const [genContext, setGenContext] = useState("");
  const [generating, setGenerating] = useState(false);
  const [saving, setSaving] = useState(false);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = async () => {
    if (!activeWorkspace) return;
    setLoading(true);
    setError(null);
    try {
      const [p, i, f] = await Promise.all([
        apiRequest<PRDItem[]>("/prds"),
        apiRequest<InsightItem[]>("/insights"),
        apiRequest<FeatureProposal[]>("/features"),
      ]);
      setPrds(p);
      setInsights(i);
      setFeatures(f);
      if (p.length > 0 && !selected) selectPrd(p[0]);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load PRDs.");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [activeWorkspace?.id]);

  const selectPrd = (prd: PRDItem) => {
    setSelected(prd);
    setDraftTitle(prd.title);
    setDraftSections({ ...prd.sections });
    setChangeSummary("");
  };

  const handleGenerate = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!genInsightId && !genFeatureId) {
      toast("Select an insight or feature proposal.", "error");
      return;
    }
    setGenerating(true);
    try {
      const prd = await apiRequest<PRDItem>("/prds/generate", {
        method: "POST",
        body: JSON.stringify({
          insight_id: genInsightId || null,
          feature_id: genFeatureId || null,
          additional_context: genContext,
        }),
      });
      toast("PRD draft generated!");
      setShowGenerate(false);
      setGenContext("");
      await load();
      selectPrd(prd);
    } catch (err) {
      toast(err instanceof Error ? err.message : "PRD generation failed.", "error");
    } finally {
      setGenerating(false);
    }
  };

  const handleSave = async () => {
    if (!selected) return;
    setSaving(true);
    try {
      const updated = await apiRequest<PRDItem>(`/prds/${selected.id}`, {
        method: "PATCH",
        body: JSON.stringify({
          title: draftTitle,
          sections: draftSections,
          change_summary: changeSummary || "Manual section edits",
        }),
      });
      toast(`Saved version v${updated.current_version}.`);
      setPrds((prev) => prev.map((p) => (p.id === updated.id ? updated : p)));
      selectPrd(updated);
    } catch (err) {
      toast(err instanceof Error ? err.message : "Save failed.", "error");
    } finally {
      setSaving(false);
    }
  };

  const handleApprove = async () => {
    if (!selected) return;
    try {
      const updated = await apiRequest<PRDItem>(`/prds/${selected.id}/approve`, { method: "POST" });
      toast("PRD approved and finalized.");
      setPrds((prev) => prev.map((p) => (p.id === updated.id ? updated : p)));
      selectPrd(updated);
    } catch (err) {
      toast(err instanceof Error ? err.message : "Approve failed.", "error");
    }
  };

  const openVersions = async () => {
    if (!selected) return;
    try {
      const v = await apiRequest<PRDVersion[]>(`/prds/${selected.id}/versions`);
      setVersions(v);
      setShowVersions(true);
    } catch (err) {
      toast(err instanceof Error ? err.message : "Could not load versions.", "error");
    }
  };

  const exportUrl = selected
    ? `${API_BASE_URL}/api/v1/prds/${selected.id}/export?workspace_id=${getStoredWorkspaceId() || ""}`
    : "#";

  return (
    <AppShell>
      <PageHeader
        title="AI PRD Studio"
        description="Generate 14-section Product Requirements Documents from insights, edit with versioning, and require human approval."
        actions={
          <button
            onClick={() => setShowGenerate(true)}
            className="ps-btn-primary px-3.5 py-2 text-sm inline-flex items-center gap-1.5"
          >
            <Sparkles className="h-4 w-4" /> Generate PRD
          </button>
        }
      />

      {error && <div className="mb-4"><ErrorBanner message={error} onRetry={load} /></div>}

      {loading ? (
        <SkeletonCard className="h-96" />
      ) : prds.length === 0 ? (
        <EmptyState
          title="No PRDs generated yet"
          description="Generate your first structured 14-section PRD draft from an insight or prioritized feature."
          action={
            <button onClick={() => setShowGenerate(true)} className="ps-btn-primary px-4 py-2 text-sm">
              Generate PRD
            </button>
          }
        />
      ) : (
        <div className="grid grid-cols-1 lg:grid-cols-4 gap-5">
          {/* PRD list */}
          <div className="space-y-2 lg:col-span-1">
            {prds.map((p) => (
              <button
                key={p.id}
                onClick={() => selectPrd(p)}
                className={`w-full text-left ps-card p-3.5 transition-colors ${
                  selected?.id === p.id
                    ? "border-teal-500 ring-1 ring-teal-500/40"
                    : "hover:border-slate-300"
                }`}
              >
                <div className="flex items-start gap-2">
                  <FileText className="h-4 w-4 mt-0.5 text-teal-600 shrink-0" />
                  <div className="min-w-0">
                    <div className="text-sm font-semibold truncate">{p.title}</div>
                    <div className="mt-1 flex flex-wrap gap-1.5">
                      <Badge tone={p.status === "approved" ? "emerald" : "amber"}>{p.status}</Badge>
                      <Badge>v{p.current_version}</Badge>
                    </div>
                  </div>
                </div>
              </button>
            ))}
          </div>

          {/* PRD Editor */}
          {selected && (
            <div className="lg:col-span-3 space-y-4">
              <div className="ps-card p-5 space-y-3">
                <div className="flex flex-wrap items-center justify-between gap-3">
                  <div className="flex flex-wrap gap-2">
                    <Badge tone={selected.status === "approved" ? "emerald" : "amber"}>
                      {selected.status.toUpperCase()}
                    </Badge>
                    <Badge tone="blue">Version v{selected.current_version}</Badge>
                    {selected.is_ai_generated && <Badge tone="purple">AI-Generated Draft</Badge>}
                    {selected.is_demo_output && <Badge tone="amber">Demo Mode</Badge>}
                  </div>
                  <div className="flex flex-wrap gap-2">
                    <button onClick={openVersions} className="ps-btn-secondary px-3 py-1.5 text-xs inline-flex items-center gap-1">
                      <History className="h-3.5 w-3.5" /> Versions
                    </button>
                    <a
                      href={exportUrl}
                      className="ps-btn-secondary px-3 py-1.5 text-xs inline-flex items-center gap-1"
                    >
                      <Download className="h-3.5 w-3.5" /> Export MD
                    </a>
                    {selected.status !== "approved" && (
                      <button onClick={handleApprove} className="ps-btn-secondary px-3 py-1.5 text-xs inline-flex items-center gap-1 text-emerald-700 border-emerald-200">
                        <Check className="h-3.5 w-3.5" /> Approve PRD
                      </button>
                    )}
                    <button onClick={handleSave} disabled={saving} className="ps-btn-primary px-3 py-1.5 text-xs inline-flex items-center gap-1">
                      <Save className="h-3.5 w-3.5" /> {saving ? "Saving..." : "Save version"}
                    </button>
                  </div>
                </div>

                <div>
                  <label className="block text-xs font-medium text-slate-500 mb-1">PRD Title</label>
                  <input
                    value={draftTitle}
                    onChange={(e) => setDraftTitle(e.target.value)}
                    className="ps-input w-full px-3 py-2 text-base font-semibold"
                  />
                </div>
                <input
                  value={changeSummary}
                  onChange={(e) => setChangeSummary(e.target.value)}
                  placeholder="Optional change summary for version history..."
                  className="ps-input w-full px-3 py-1.5 text-xs"
                />
              </div>

              {selected.linked_evidence.length > 0 && (
                <div className="ps-card p-4">
                  <div className="text-xs font-semibold uppercase text-slate-500 mb-2">
                    Linked Customer Evidence ({selected.linked_evidence.length})
                  </div>
                  <div className="grid grid-cols-1 md:grid-cols-2 gap-2">
                    {selected.linked_evidence.slice(0, 4).map((ev) => (
                      <div key={ev.id} className="rounded-lg bg-[var(--bg-subtle)] p-2.5 text-xs">
                        “{ev.excerpt}”
                        <div className="text-[11px] text-slate-400 mt-1">{ev.source} · {ev.product_area}</div>
                      </div>
                    ))}
                  </div>
                </div>
              )}

              <div className="ps-card p-5 space-y-5">
                {PRD_SECTIONS.map(({ key, label }) => (
                  <div key={key}>
                    <label htmlFor={`sec-${key}`} className="block text-sm font-semibold mb-1.5">
                      {label}
                    </label>
                    <textarea
                      id={`sec-${key}`}
                      rows={4}
                      value={draftSections[key] || ""}
                      onChange={(e) =>
                        setDraftSections((prev) => ({ ...prev, [key]: e.target.value }))
                      }
                      className="ps-input w-full p-3 text-sm leading-relaxed"
                    />
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>
      )}

      {/* Generate Modal */}
      {showGenerate && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4" role="dialog" aria-modal="true">
          <div className="ps-card w-full max-w-lg p-6 shadow-xl">
            <div className="flex justify-between items-center mb-4">
              <h3 className="text-lg font-semibold">Generate AI PRD Draft</h3>
              <button onClick={() => setShowGenerate(false)} aria-label="Close"><X className="h-5 w-5" /></button>
            </div>
            <form onSubmit={handleGenerate} className="space-y-4">
              <div>
                <label className="block text-sm font-medium mb-1">Source Insight</label>
                <select value={genInsightId} onChange={(e) => setGenInsightId(e.target.value)} className="ps-input w-full px-3 py-2 text-sm">
                  <option value="">Select insight...</option>
                  {insights.map((ins) => (
                    <option key={ins.id} value={ins.id}>{ins.title} ({ins.status})</option>
                  ))}
                </select>
              </div>
              <div>
                <label className="block text-sm font-medium mb-1">Source Feature Proposal</label>
                <select value={genFeatureId} onChange={(e) => setGenFeatureId(e.target.value)} className="ps-input w-full px-3 py-2 text-sm">
                  <option value="">Select feature proposal...</option>
                  {features.map((f) => (
                    <option key={f.id} value={f.id}>{f.title}</option>
                  ))}
                </select>
              </div>
              <div>
                <label className="block text-sm font-medium mb-1">Additional PM context (optional)</label>
                <textarea rows={3} value={genContext} onChange={(e) => setGenContext(e.target.value)} placeholder="Constraints, launch target, or technical notes..." className="ps-input w-full p-2.5 text-sm" />
              </div>
              <div className="flex justify-end gap-2">
                <button type="button" onClick={() => setShowGenerate(false)} className="ps-btn-secondary px-4 py-2 text-sm">Cancel</button>
                <button type="submit" disabled={generating} className="ps-btn-primary px-4 py-2 text-sm">
                  {generating ? "Drafting..." : "Generate draft"}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* Version History Modal */}
      {showVersions && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4" role="dialog" aria-modal="true">
          <div className="ps-card w-full max-w-lg max-h-[80vh] overflow-y-auto p-6 shadow-xl space-y-3">
            <div className="flex justify-between items-center">
              <h3 className="text-lg font-semibold">Version History</h3>
              <button onClick={() => setShowVersions(false)} aria-label="Close"><X className="h-5 w-5" /></button>
            </div>
            {versions.map((v) => (
              <div key={v.id} className="rounded-lg border border-[var(--border-subtle)] p-3 text-xs space-y-1">
                <div className="flex justify-between">
                  <span className="font-semibold">v{v.version_number} — {v.title}</span>
                  <span className="text-slate-400">{formatDate(v.created_at)}</span>
                </div>
                <p className="text-slate-500">{v.change_summary || "No summary"}</p>
              </div>
            ))}
          </div>
        </div>
      )}
    </AppShell>
  );
}

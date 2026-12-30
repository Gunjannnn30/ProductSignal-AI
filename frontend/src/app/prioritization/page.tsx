"use client";

import React, { useEffect, useState } from "react";
import { Calculator, History, Plus, X } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { useApp } from "@/components/AppContext";
import { Badge, EmptyState, ErrorBanner, PageHeader, SkeletonCard } from "@/components/UI";
import { apiRequest, formatDate } from "@/lib/api";
import { FeatureProposal, InsightItem } from "@/types";

const IMPACT_OPTIONS = [
  { value: 0.25, label: "0.25 — Minimal" },
  { value: 0.5, label: "0.5 — Low" },
  { value: 1.0, label: "1.0 — Medium" },
  { value: 2.0, label: "2.0 — High" },
  { value: 3.0, label: "3.0 — Massive" },
];

export default function PrioritizationPage() {
  const { activeWorkspace, toast } = useApp();
  const [features, setFeatures] = useState<FeatureProposal[]>([]);
  const [insights, setInsights] = useState<InsightItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [showNew, setShowNew] = useState(false);
  const [newTitle, setNewTitle] = useState("");
  const [newDesc, setNewDesc] = useState("");
  const [newArea, setNewArea] = useState("General");
  const [newInsightId, setNewInsightId] = useState("");

  const [scoring, setScoring] = useState<FeatureProposal | null>(null);
  const [reach, setReach] = useState("500");
  const [impact, setImpact] = useState("2");
  const [confidence, setConfidence] = useState("0.8");
  const [effort, setEffort] = useState("2");
  const [assumptions, setAssumptions] = useState("");
  const [rationale, setRationale] = useState("");
  const [isAiEst, setIsAiEst] = useState(false);
  const [historyFeature, setHistoryFeature] = useState<FeatureProposal | null>(null);

  const load = async () => {
    if (!activeWorkspace) return;
    setLoading(true);
    setError(null);
    try {
      const [f, i] = await Promise.all([
        apiRequest<FeatureProposal[]>("/features"),
        apiRequest<InsightItem[]>("/insights"),
      ]);
      setFeatures(f);
      setInsights(i);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load feature proposals.");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [activeWorkspace?.id]);

  const previewScore = (() => {
    const r = parseFloat(reach);
    const im = parseFloat(impact);
    const c = parseFloat(confidence);
    const ef = parseFloat(effort);
    if ([r, im, c, ef].some((n) => Number.isNaN(n)) || ef <= 0 || r <= 0 || c <= 0 || c > 1) {
      return null;
    }
    return ((r * im * c) / ef).toFixed(2);
  })();

  const handleCreateFeature = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await apiRequest("/features", {
        method: "POST",
        body: JSON.stringify({
          title: newTitle,
          description: newDesc,
          product_area: newArea,
          insight_id: newInsightId || null,
        }),
      });
      toast("Feature proposal created.");
      setNewTitle("");
      setNewDesc("");
      setShowNew(false);
      load();
    } catch (err) {
      toast(err instanceof Error ? err.message : "Could not create feature.", "error");
    }
  };

  const openScorer = (f: FeatureProposal) => {
    setScoring(f);
    const latest = f.rice_scores[0];
    setReach(latest ? String(latest.reach) : "500");
    setImpact(latest ? String(latest.impact) : "2");
    setConfidence(latest ? String(latest.confidence) : "0.8");
    setEffort(latest ? String(latest.effort) : "2");
    setAssumptions(latest?.assumptions || "");
    setRationale(latest?.rationale || "");
    setIsAiEst(false);
  };

  const handleSaveScore = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!scoring) return;
    const ef = parseFloat(effort);
    if (Number.isNaN(ef) || ef <= 0) {
      toast("Effort must be greater than zero.", "error");
      return;
    }
    try {
      await apiRequest(`/features/${scoring.id}/rice`, {
        method: "POST",
        body: JSON.stringify({
          reach: parseFloat(reach),
          impact: parseFloat(impact),
          confidence: parseFloat(confidence),
          effort: ef,
          assumptions,
          rationale,
          is_ai_estimate: isAiEst,
        }),
      });
      toast("RICE score saved to history.");
      setScoring(null);
      load();
    } catch (err) {
      toast(err instanceof Error ? err.message : "Failed to save score.", "error");
    }
  };

  return (
    <AppShell>
      <PageHeader
        title="RICE Feature Prioritization"
        description="Transparent formula: RICE = (Reach × Impact × Confidence) / Effort. All estimates remain editable."
        actions={
          <button
            onClick={() => setShowNew(true)}
            className="ps-btn-primary px-3.5 py-2 text-sm inline-flex items-center gap-1.5"
          >
            <Plus className="h-4 w-4" /> New proposal
          </button>
        }
      />

      <div className="ps-card p-4 mb-5 flex flex-wrap gap-6 text-xs text-slate-600 dark:text-slate-300">
        <div><strong>Reach:</strong> Estimated users affected per month</div>
        <div><strong>Impact:</strong> 0.25 (Minimal) to 3.0 (Massive)</div>
        <div><strong>Confidence:</strong> Decimal 0.1–1.0 (e.g. 0.8 = 80%)</div>
        <div><strong>Effort:</strong> Person-months (&gt; 0)</div>
      </div>

      {error && <div className="mb-4"><ErrorBanner message={error} onRetry={load} /></div>}

      {loading ? (
        <SkeletonCard className="h-64" />
      ) : features.length === 0 ? (
        <EmptyState
          title="No feature proposals yet"
          description="Create a feature proposal linked to an insight and score it with RICE."
          action={
            <button onClick={() => setShowNew(true)} className="ps-btn-primary px-4 py-2 text-sm">
              Create first proposal
            </button>
          }
        />
      ) : (
        <div className="ps-card overflow-hidden">
          <div className="overflow-x-auto">
            <table className="w-full text-sm text-left">
              <thead className="bg-[var(--bg-subtle)] text-xs uppercase text-slate-500 border-b border-[var(--border-subtle)]">
                <tr>
                  <th className="px-4 py-3 font-medium">Rank</th>
                  <th className="px-4 py-3 font-medium">Feature Proposal</th>
                  <th className="px-4 py-3 font-medium">Area</th>
                  <th className="px-4 py-3 font-medium">Latest Calculation</th>
                  <th className="px-4 py-3 font-medium">RICE Score</th>
                  <th className="px-4 py-3 font-medium text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[var(--border-subtle)]">
                {features.map((f, idx) => {
                  const latest = f.rice_scores[0];
                  return (
                    <tr key={f.id}>
                      <td className="px-4 py-3 font-mono text-slate-500">#{idx + 1}</td>
                      <td className="px-4 py-3 max-w-md">
                        <div className="font-semibold">{f.title}</div>
                        <div className="text-xs text-slate-500 line-clamp-2">{f.description}</div>
                        {f.insight_title && (
                          <div className="mt-1 text-[11px] text-teal-600">
                            Insight: {f.insight_title}
                          </div>
                        )}
                      </td>
                      <td className="px-4 py-3">
                        <Badge tone="blue">{f.product_area}</Badge>
                      </td>
                      <td className="px-4 py-3 text-xs text-slate-600 dark:text-slate-300">
                        {latest ? (
                          <div>
                            <span className="font-mono">
                              ({latest.reach} × {latest.impact} × {latest.confidence}) / {latest.effort}
                            </span>
                            {latest.is_ai_estimate && (
                              <div className="mt-1">
                                <Badge tone="amber">AI Estimate</Badge>
                              </div>
                            )}
                          </div>
                        ) : (
                          "Not scored"
                        )}
                      </td>
                      <td className="px-4 py-3">
                        {f.latest_rice_score !== null ? (
                          <span className="text-lg font-bold text-teal-700 dark:text-teal-300">
                            {f.latest_rice_score.toFixed(1)}
                          </span>
                        ) : (
                          "—"
                        )}
                      </td>
                      <td className="px-4 py-3 text-right whitespace-nowrap space-x-1.5">
                        <button
                          onClick={() => openScorer(f)}
                          className="ps-btn-primary px-2.5 py-1.5 text-xs inline-flex items-center gap-1"
                        >
                          <Calculator className="h-3.5 w-3.5" /> Score
                        </button>
                        {f.rice_scores.length > 0 && (
                          <button
                            onClick={() => setHistoryFeature(f)}
                            className="ps-btn-secondary px-2.5 py-1.5 text-xs inline-flex items-center gap-1"
                          >
                            <History className="h-3.5 w-3.5" /> {f.rice_scores.length}
                          </button>
                        )}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* Create Feature Modal */}
      {showNew && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4" role="dialog" aria-modal="true">
          <div className="ps-card w-full max-w-lg p-6 shadow-xl">
            <div className="flex justify-between items-center mb-4">
              <h3 className="text-lg font-semibold">New Feature Proposal</h3>
              <button onClick={() => setShowNew(false)} aria-label="Close"><X className="h-5 w-5" /></button>
            </div>
            <form onSubmit={handleCreateFeature} className="space-y-4">
              <div>
                <label className="block text-sm font-medium mb-1">Title</label>
                <input required minLength={3} value={newTitle} onChange={(e) => setNewTitle(e.target.value)} className="ps-input w-full px-3 py-2 text-sm" />
              </div>
              <div>
                <label className="block text-sm font-medium mb-1">Description</label>
                <textarea rows={3} value={newDesc} onChange={(e) => setNewDesc(e.target.value)} className="ps-input w-full p-2.5 text-sm" />
              </div>
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block text-sm font-medium mb-1">Product area</label>
                  <input value={newArea} onChange={(e) => setNewArea(e.target.value)} className="ps-input w-full px-3 py-2 text-sm" />
                </div>
                <div>
                  <label className="block text-sm font-medium mb-1">Linked insight</label>
                  <select value={newInsightId} onChange={(e) => setNewInsightId(e.target.value)} className="ps-input w-full px-3 py-2 text-sm">
                    <option value="">None</option>
                    {insights.map((ins) => (
                      <option key={ins.id} value={ins.id}>{ins.title} ({ins.status})</option>
                    ))}
                  </select>
                </div>
              </div>
              <div className="flex justify-end gap-2">
                <button type="button" onClick={() => setShowNew(false)} className="ps-btn-secondary px-4 py-2 text-sm">Cancel</button>
                <button type="submit" className="ps-btn-primary px-4 py-2 text-sm">Create</button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* RICE Scorer Modal */}
      {scoring && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4" role="dialog" aria-modal="true">
          <div className="ps-card w-full max-w-lg p-6 shadow-xl">
            <div className="flex justify-between items-center mb-3">
              <h3 className="text-lg font-semibold">Score RICE: {scoring.title}</h3>
              <button onClick={() => setScoring(null)} aria-label="Close"><X className="h-5 w-5" /></button>
            </div>
            <form onSubmit={handleSaveScore} className="space-y-4">
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block text-xs font-medium mb-1">Reach (users/month)</label>
                  <input type="number" step="any" min="1" required value={reach} onChange={(e) => setReach(e.target.value)} className="ps-input w-full px-3 py-2 text-sm" />
                </div>
                <div>
                  <label className="block text-xs font-medium mb-1">Impact</label>
                  <select value={impact} onChange={(e) => setImpact(e.target.value)} className="ps-input w-full px-3 py-2 text-sm">
                    {IMPACT_OPTIONS.map((o) => <option key={o.value} value={o.value}>{o.label}</option>)}
                  </select>
                </div>
                <div>
                  <label className="block text-xs font-medium mb-1">Confidence (0.1 – 1.0)</label>
                  <input type="number" step="0.05" min="0.05" max="1" required value={confidence} onChange={(e) => setConfidence(e.target.value)} className="ps-input w-full px-3 py-2 text-sm" />
                </div>
                <div>
                  <label className="block text-xs font-medium mb-1">Effort (person-months &gt; 0)</label>
                  <input type="number" step="0.1" min="0.1" required value={effort} onChange={(e) => setEffort(e.target.value)} className="ps-input w-full px-3 py-2 text-sm" />
                </div>
              </div>
              <div className="rounded-lg bg-teal-50 border border-teal-200 p-3 text-center dark:bg-teal-950/40 dark:border-teal-800">
                <div className="text-xs text-teal-700 dark:text-teal-300">Calculated RICE Score</div>
                <div className="text-3xl font-bold text-teal-800 dark:text-teal-200">
                  {previewScore ?? "Invalid inputs"}
                </div>
              </div>
              <div>
                <label className="block text-xs font-medium mb-1">Assumptions</label>
                <textarea rows={2} value={assumptions} onChange={(e) => setAssumptions(e.target.value)} placeholder="Explain Reach/Impact assumptions..." className="ps-input w-full p-2 text-sm" />
              </div>
              <div>
                <label className="block text-xs font-medium mb-1">Decision rationale</label>
                <textarea rows={2} value={rationale} onChange={(e) => setRationale(e.target.value)} placeholder="Why this priority matters now..." className="ps-input w-full p-2 text-sm" />
              </div>
              <label className="flex items-center gap-2 text-xs">
                <input type="checkbox" checked={isAiEst} onChange={(e) => setIsAiEst(e.target.checked)} className="accent-teal-600" />
                Mark this entry as an AI-assisted estimate
              </label>
              <div className="flex justify-end gap-2">
                <button type="button" onClick={() => setScoring(null)} className="ps-btn-secondary px-4 py-2 text-sm">Cancel</button>
                <button type="submit" disabled={!previewScore} className="ps-btn-primary px-4 py-2 text-sm">Save score</button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* History Modal */}
      {historyFeature && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4" role="dialog" aria-modal="true">
          <div className="ps-card w-full max-w-lg max-h-[80vh] overflow-y-auto p-6 shadow-xl space-y-3">
            <div className="flex justify-between items-center">
              <h3 className="text-lg font-semibold">RICE History: {historyFeature.title}</h3>
              <button onClick={() => setHistoryFeature(null)} aria-label="Close"><X className="h-5 w-5" /></button>
            </div>
            {historyFeature.rice_scores.map((s) => (
              <div key={s.id} className="rounded-lg border border-[var(--border-subtle)] p-3 text-xs space-y-1">
                <div className="flex justify-between items-center">
                  <span className="font-bold text-base text-teal-700 dark:text-teal-300">{s.score}</span>
                  <span className="text-slate-400">{formatDate(s.created_at)}</span>
                </div>
                <div className="font-mono text-slate-600 dark:text-slate-300">
                  ({s.reach} × {s.impact} × {s.confidence}) / {s.effort}
                </div>
                {s.assumptions && <div><strong>Assumptions:</strong> {s.assumptions}</div>}
                {s.rationale && <div><strong>Rationale:</strong> {s.rationale}</div>}
                {s.is_ai_estimate && <Badge tone="amber">AI Estimate</Badge>}
              </div>
            ))}
          </div>
        </div>
      )}
    </AppShell>
  );
}

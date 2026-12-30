"use client";

import React, { useEffect, useState } from "react";
import { GitMerge, Scissors, Sparkles, X } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { useApp } from "@/components/AppContext";
import {
  Badge,
  EmptyState,
  ErrorBanner,
  PageHeader,
  sentimentTone,
  SkeletonCard,
} from "@/components/UI";
import { apiRequest, formatDate } from "@/lib/api";
import { ThemeItem } from "@/types";

export default function ThemesPage() {
  const { activeWorkspace, toast } = useApp();
  const [themes, setThemes] = useState<ThemeItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [clustering, setClustering] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [threshold, setThreshold] = useState(0.45);

  const [mergeSrc, setMergeSrc] = useState<ThemeItem | null>(null);
  const [mergeTargetId, setMergeTargetId] = useState("");
  const [mergeName, setMergeName] = useState("");

  const [splitSrc, setSplitSrc] = useState<ThemeItem | null>(null);
  const [splitName, setSplitName] = useState("");
  const [splitIds, setSplitIds] = useState<string[]>([]);

  const load = async () => {
    if (!activeWorkspace) return;
    setLoading(true);
    setError(null);
    try {
      const res = await apiRequest<ThemeItem[]>("/themes");
      setThemes(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load themes.");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [activeWorkspace?.id]);

  const handleCluster = async () => {
    setClustering(true);
    try {
      const res = await apiRequest<ThemeItem[]>("/themes/cluster", {
        method: "POST",
        body: JSON.stringify({ similarity_threshold: threshold, min_cluster_size: 1 }),
      });
      setThemes(res);
      toast(`Generated ${res.length} theme(s) using cosine similarity >= ${threshold}.`);
    } catch (err) {
      toast(err instanceof Error ? err.message : "Clustering failed.", "error");
    } finally {
      setClustering(false);
    }
  };

  const handleMerge = async () => {
    if (!mergeSrc || !mergeTargetId) return;
    try {
      await apiRequest("/themes/merge", {
        method: "POST",
        body: JSON.stringify({
          source_theme_id: mergeSrc.id,
          target_theme_id: mergeTargetId,
          new_name: mergeName || undefined,
        }),
      });
      toast("Themes merged.");
      setMergeSrc(null);
      setMergeTargetId("");
      setMergeName("");
      load();
    } catch (err) {
      toast(err instanceof Error ? err.message : "Merge failed.", "error");
    }
  };

  const handleSplit = async () => {
    if (!splitSrc || !splitName.trim() || splitIds.length === 0) return;
    try {
      await apiRequest(`/themes/${splitSrc.id}/split`, {
        method: "POST",
        body: JSON.stringify({
          new_theme_name: splitName,
          feedback_ids: splitIds,
        }),
      });
      toast("Created split theme.");
      setSplitSrc(null);
      setSplitName("");
      setSplitIds([]);
      load();
    } catch (err) {
      toast(err instanceof Error ? err.message : "Split failed.", "error");
    }
  };

  return (
    <AppShell>
      <PageHeader
        title="Semantic Themes"
        description="Feedback grouped via greedy cosine-similarity clustering over embeddings. Merge or split themes manually."
        actions={
          <div className="flex items-center gap-3">
            <label className="flex items-center gap-2 text-xs text-slate-600 dark:text-slate-300">
              Threshold: <strong>{threshold.toFixed(2)}</strong>
              <input
                type="range"
                min={0.2}
                max={0.8}
                step={0.05}
                value={threshold}
                onChange={(e) => setThreshold(parseFloat(e.target.value))}
                className="w-24 accent-teal-600"
                aria-label="Similarity threshold"
              />
            </label>
            <button
              onClick={handleCluster}
              disabled={clustering}
              className="ps-btn-primary px-3.5 py-2 text-sm inline-flex items-center gap-1.5"
            >
              <Sparkles className="h-4 w-4" />
              {clustering ? "Clustering..." : "Run clustering"}
            </button>
          </div>
        }
      />

      {error && <div className="mb-4"><ErrorBanner message={error} onRetry={load} /></div>}

      {loading ? (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
          <SkeletonCard className="h-48" />
          <SkeletonCard className="h-48" />
        </div>
      ) : themes.length === 0 ? (
        <EmptyState
          title="No themes generated yet"
          description="Click Run clustering to generate embeddings and group related customer feedback into themes."
          action={
            <button onClick={handleCluster} className="ps-btn-primary px-4 py-2 text-sm">
              Run clustering
            </button>
          }
        />
      ) : (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
          {themes.map((t) => (
            <div key={t.id} className="ps-card p-5 flex flex-col gap-3">
              <div className="flex items-start justify-between gap-3">
                <div>
                  <h3 className="text-base font-semibold">{t.name}</h3>
                  <div className="mt-1 flex flex-wrap items-center gap-2 text-xs text-slate-500">
                    <Badge tone="teal">{t.feedback_count} items</Badge>
                    <Badge tone="blue">{t.product_area}</Badge>
                    {t.is_manual && <Badge tone="purple">Manually curated</Badge>}
                    <span>
                      {formatDate(t.first_seen_at)} – {formatDate(t.last_seen_at)}
                    </span>
                  </div>
                </div>
                <div className="flex gap-1.5 shrink-0">
                  <button
                    onClick={() => {
                      setMergeSrc(t);
                      setMergeTargetId(themes.find((x) => x.id !== t.id)?.id || "");
                    }}
                    className="ps-btn-secondary p-1.5 text-xs"
                    title="Merge into another theme"
                    aria-label="Merge theme"
                  >
                    <GitMerge className="h-4 w-4" />
                  </button>
                  <button
                    onClick={() => {
                      setSplitSrc(t);
                      setSplitName("");
                      setSplitIds([]);
                    }}
                    disabled={t.feedback_count < 2}
                    className="ps-btn-secondary p-1.5 text-xs disabled:opacity-40"
                    title="Split selected items into a new theme"
                    aria-label="Split theme"
                  >
                    <Scissors className="h-4 w-4" />
                  </button>
                </div>
              </div>

              <p className="text-xs text-slate-600 dark:text-slate-300">{t.description}</p>

              <div className="space-y-2 border-t border-[var(--border-subtle)] pt-3">
                <div className="text-xs font-medium text-slate-500 uppercase">
                  Representative Evidence (real linked records)
                </div>
                {t.representative_feedback.slice(0, 3).map((rf) => (
                  <div
                    key={rf.id}
                    className="rounded-lg bg-[var(--bg-subtle)] p-2.5 text-xs space-y-1"
                  >
                    <p className="text-slate-800 dark:text-slate-100">“{rf.feedback_text}”</p>
                    <div className="flex flex-wrap items-center gap-2 text-[11px] text-slate-500">
                      <span>{rf.source}</span>
                      {rf.sentiment && (
                        <Badge tone={sentimentTone(rf.sentiment)}>{rf.sentiment}</Badge>
                      )}
                      {rf.similarity_score !== null && (
                        <span className="font-mono">sim: {rf.similarity_score.toFixed(2)}</span>
                      )}
                    </div>
                  </div>
                ))}
              </div>
              <div className="text-[11px] text-slate-400">
                Method: <code>{t.clustering_method}</code> · Threshold: {t.similarity_threshold}
              </div>
            </div>
          ))}
        </div>
      )}

      {/* Merge Modal */}
      {mergeSrc && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4" role="dialog" aria-modal="true">
          <div className="ps-card w-full max-w-md p-6 shadow-xl space-y-4">
            <div className="flex justify-between items-center">
              <h3 className="text-lg font-semibold">Merge Theme</h3>
              <button onClick={() => setMergeSrc(null)} aria-label="Close"><X className="h-5 w-5" /></button>
            </div>
            <p className="text-sm text-slate-600 dark:text-slate-300">
              Merge <strong>{mergeSrc.name}</strong> into:
            </p>
            <select
              value={mergeTargetId}
              onChange={(e) => setMergeTargetId(e.target.value)}
              className="ps-input w-full px-3 py-2 text-sm"
            >
              {themes.filter((x) => x.id !== mergeSrc.id).map((x) => (
                <option key={x.id} value={x.id}>{x.name} ({x.feedback_count})</option>
              ))}
            </select>
            <input
              value={mergeName}
              onChange={(e) => setMergeName(e.target.value)}
              placeholder="Optional new merged theme name"
              className="ps-input w-full px-3 py-2 text-sm"
            />
            <div className="flex justify-end gap-2">
              <button onClick={() => setMergeSrc(null)} className="ps-btn-secondary px-4 py-2 text-sm">Cancel</button>
              <button onClick={handleMerge} className="ps-btn-primary px-4 py-2 text-sm">Merge themes</button>
            </div>
          </div>
        </div>
      )}

      {/* Split Modal */}
      {splitSrc && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4" role="dialog" aria-modal="true">
          <div className="ps-card w-full max-w-lg max-h-[85vh] overflow-y-auto p-6 shadow-xl space-y-4">
            <div className="flex justify-between items-center">
              <h3 className="text-lg font-semibold">Split Theme</h3>
              <button onClick={() => setSplitSrc(null)} aria-label="Close"><X className="h-5 w-5" /></button>
            </div>
            <input
              value={splitName}
              onChange={(e) => setSplitName(e.target.value)}
              placeholder="New theme name"
              className="ps-input w-full px-3 py-2 text-sm"
            />
            <div className="space-y-2">
              <div className="text-xs font-medium text-slate-500">Select feedback items to move:</div>
              {splitSrc.representative_feedback.map((rf) => (
                <label key={rf.id} className="flex items-start gap-2 rounded-lg border border-[var(--border-subtle)] p-2.5 text-xs cursor-pointer">
                  <input
                    type="checkbox"
                    checked={splitIds.includes(rf.id)}
                    onChange={(e) =>
                      setSplitIds((prev) =>
                        e.target.checked ? [...prev, rf.id] : prev.filter((id) => id !== rf.id)
                      )
                    }
                    className="mt-0.5 accent-teal-600"
                  />
                  <span>{rf.feedback_text}</span>
                </label>
              ))}
            </div>
            <div className="flex justify-end gap-2">
              <button onClick={() => setSplitSrc(null)} className="ps-btn-secondary px-4 py-2 text-sm">Cancel</button>
              <button
                onClick={handleSplit}
                disabled={!splitName.trim() || splitIds.length === 0}
                className="ps-btn-primary px-4 py-2 text-sm"
              >
                Create split theme
              </button>
            </div>
          </div>
        </div>
      )}
    </AppShell>
  );
}

"use client";

import React, { useEffect, useState } from "react";
import { AppShell } from "@/components/AppShell";
import { useApp } from "@/components/AppContext";
import { Badge, ErrorBanner, PageHeader, SkeletonCard } from "@/components/UI";
import { apiRequest, formatDate, formatNum, formatPct } from "@/lib/api";
import { AIOpsMetrics } from "@/types";

export default function AIOpsPage() {
  const { activeWorkspace } = useApp();
  const [metrics, setMetrics] = useState<AIOpsMetrics | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = async () => {
    if (!activeWorkspace) return;
    setLoading(true);
    setError(null);
    try {
      const data = await apiRequest<AIOpsMetrics>("/ai/metrics");
      setMetrics(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load AI operations metrics.");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [activeWorkspace?.id]);

  return (
    <AppShell>
      <PageHeader
        title="AI Operations & Observability"
        description="Live pipeline metrics, human correction rates, latency, token usage, and reproducible evaluation results. Unmeasured metrics display explicitly as Unavailable."
      />

      {error && <div className="mb-4"><ErrorBanner message={error} onRetry={load} /></div>}

      {loading || !metrics ? (
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
          <SkeletonCard /><SkeletonCard /><SkeletonCard /><SkeletonCard />
        </div>
      ) : (
        <div className="space-y-6">
          <div className="ps-card p-4 flex flex-wrap items-center gap-3 text-xs">
            <Badge tone="teal">Provider: {metrics.configured_provider}</Badge>
            <Badge tone="blue">Model: {metrics.configured_model}</Badge>
            <Badge>Prompt: {metrics.prompt_version}</Badge>
            <Badge tone={metrics.langfuse_enabled ? "emerald" : "neutral"}>
              Langfuse: {metrics.langfuse_enabled ? "Connected" : "Disabled (optional)"}
            </Badge>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
            <div className="ps-card p-5">
              <div className="text-xs text-slate-500">Eval Accuracy (Held-Out)</div>
              <div className="text-2xl font-semibold mt-1">
                {metrics.evaluation.available ? formatPct(metrics.evaluation.accuracy) : "Unavailable"}
              </div>
              <div className="text-xs text-slate-500 mt-1">
                {metrics.evaluation.available
                  ? `n=${metrics.evaluation.sample_size} · Macro F1 ${formatPct(metrics.evaluation.macro_f1)} (${metrics.evaluation.provider})`
                  : "Run evaluations/run.py"}
              </div>
            </div>

            <div className="ps-card p-5">
              <div className="text-xs text-slate-500">Processing Success Rate</div>
              <div className="text-2xl font-semibold mt-1">
                {formatPct(metrics.processing_success_rate)}
              </div>
              <div className="text-xs text-slate-500 mt-1">
                n={metrics.trace_sample_size} traces · {metrics.failed_trace_count} errors
              </div>
            </div>

            <div className="ps-card p-5">
              <div className="text-xs text-slate-500">Avg / P95 Latency</div>
              <div className="text-2xl font-semibold mt-1">
                {formatNum(metrics.avg_latency_ms, " ms")}
              </div>
              <div className="text-xs text-slate-500 mt-1">
                p95: {formatNum(metrics.p95_latency_ms, " ms")}
              </div>
            </div>

            <div className="ps-card p-5">
              <div className="text-xs text-slate-500">Human Correction Rate</div>
              <div className="text-2xl font-semibold mt-1">
                {formatPct(metrics.human_correction_rate)}
              </div>
              <div className="text-xs text-slate-500 mt-1">
                {metrics.human_correction_count} / {metrics.classification_sample_size} classifications
              </div>
            </div>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
            <div className="ps-card p-4">
              <div className="text-xs text-slate-500">Total Tokens (In / Out)</div>
              <div className="text-lg font-semibold mt-1">
                {metrics.total_input_tokens !== null
                  ? `${metrics.total_input_tokens} / ${metrics.total_output_tokens ?? 0}`
                  : "Unavailable"}
              </div>
            </div>
            <div className="ps-card p-4">
              <div className="text-xs text-slate-500">Estimated API Cost</div>
              <div className="text-lg font-semibold mt-1">
                {metrics.estimated_cost_usd !== null
                  ? `$${metrics.estimated_cost_usd.toFixed(6)}`
                  : "Unavailable"}
              </div>
            </div>
            <div className="ps-card p-4">
              <div className="text-xs text-slate-500">Failed Jobs</div>
              <div className="text-lg font-semibold mt-1">{metrics.failed_jobs_count}</div>
            </div>
          </div>

          <div className="ps-card p-5 overflow-hidden">
            <h2 className="text-base font-semibold mb-3">Recent Pipeline Jobs</h2>
            {metrics.recent_jobs.length === 0 ? (
              <p className="text-sm text-slate-500">No jobs recorded yet.</p>
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full text-xs text-left">
                  <thead className="bg-[var(--bg-subtle)] uppercase text-slate-500">
                    <tr>
                      <th className="p-2.5">Type</th>
                      <th className="p-2.5">Status</th>
                      <th className="p-2.5">Processed / Total</th>
                      <th className="p-2.5">Failed</th>
                      <th className="p-2.5">Created</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-[var(--border-subtle)]">
                    {metrics.recent_jobs.map((j) => (
                      <tr key={j.id}>
                        <td className="p-2.5 font-medium">{j.job_type}</td>
                        <td className="p-2.5">
                          <Badge tone={j.status === "completed" ? "emerald" : j.status === "failed" ? "red" : "amber"}>
                            {j.status}
                          </Badge>
                        </td>
                        <td className="p-2.5 font-mono">{j.processed_items} / {j.total_items}</td>
                        <td className="p-2.5 font-mono">{j.failed_items}</td>
                        <td className="p-2.5 text-slate-500">{formatDate(j.created_at)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>

          <div className="ps-card p-5 overflow-hidden">
            <h2 className="text-base font-semibold mb-3">Recent AI Execution Traces</h2>
            {metrics.recent_traces.length === 0 ? (
              <p className="text-sm text-slate-500">No traces recorded yet.</p>
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full text-xs text-left">
                  <thead className="bg-[var(--bg-subtle)] uppercase text-slate-500">
                    <tr>
                      <th className="p-2.5">Operation</th>
                      <th className="p-2.5">Provider / Model</th>
                      <th className="p-2.5">Prompt</th>
                      <th className="p-2.5">Status</th>
                      <th className="p-2.5">Latency</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-[var(--border-subtle)]">
                    {metrics.recent_traces.map((t) => (
                      <tr key={t.id}>
                        <td className="p-2.5 font-medium">{t.operation}</td>
                        <td className="p-2.5 font-mono">{t.provider} / {t.model_name}</td>
                        <td className="p-2.5 font-mono">{t.prompt_version}</td>
                        <td className="p-2.5">
                          <Badge tone={t.status === "success" ? "emerald" : "red"}>{t.status}</Badge>
                        </td>
                        <td className="p-2.5 font-mono">{t.latency_ms.toFixed(2)} ms</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        </div>
      )}
    </AppShell>
  );
}

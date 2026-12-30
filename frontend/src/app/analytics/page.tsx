"use client";

import React, { useEffect, useState } from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  Line,
  LineChart,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { AppShell } from "@/components/AppShell";
import { useApp } from "@/components/AppContext";
import { Badge, ErrorBanner, PageHeader, SkeletonCard } from "@/components/UI";
import { apiRequest } from "@/lib/api";
import { AnalyticsOverview, AnalyticsTrends } from "@/types";

const COLORS = ["#0d9488", "#0284c7", "#6366f1", "#f59e0b", "#e11d48", "#64748b"];

export default function AnalyticsPage() {
  const { activeWorkspace } = useApp();
  const [overview, setOverview] = useState<AnalyticsOverview | null>(null);
  const [trends, setTrends] = useState<AnalyticsTrends | null>(null);
  const [dateFrom, setDateFrom] = useState("");
  const [dateTo, setDateTo] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = async () => {
    if (!activeWorkspace) return;
    setLoading(true);
    setError(null);
    try {
      const params = {
        date_from: dateFrom ? `${dateFrom}T00:00:00Z` : undefined,
        date_to: dateTo ? `${dateTo}T23:59:59Z` : undefined,
      };
      const [ov, tr] = await Promise.all([
        apiRequest<AnalyticsOverview>("/analytics/overview", { params }),
        apiRequest<AnalyticsTrends>("/analytics/trends", { params }),
      ]);
      setOverview(ov);
      setTrends(tr);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load analytics.");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [activeWorkspace?.id, dateFrom, dateTo]);

  return (
    <AppShell>
      <PageHeader
        title="Product Analytics"
        description="Real-time metrics queried directly from PostgreSQL/SQLite workspace records."
        actions={
          <div className="flex flex-wrap items-center gap-2 text-xs">
            <input type="date" value={dateFrom} onChange={(e) => setDateFrom(e.target.value)} className="ps-input px-2.5 py-1.5" aria-label="Start date" />
            <span className="text-slate-400">to</span>
            <input type="date" value={dateTo} onChange={(e) => setDateTo(e.target.value)} className="ps-input px-2.5 py-1.5" aria-label="End date" />
            {(dateFrom || dateTo) && (
              <button onClick={() => { setDateFrom(""); setDateTo(""); }} className="text-teal-600 hover:underline">
                Reset
              </button>
            )}
          </div>
        }
      />

      {error && <div className="mb-4"><ErrorBanner message={error} onRetry={load} /></div>}

      {loading || !overview ? (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
          <SkeletonCard className="h-72" />
          <SkeletonCard className="h-72" />
          <SkeletonCard className="h-72" />
          <SkeletonCard className="h-72" />
        </div>
      ) : (
        <div className="space-y-6">
          <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
            <div className="ps-card p-4">
              <div className="text-xs text-slate-500">Total Feedback</div>
              <div className="text-2xl font-semibold mt-1">{overview.total_feedback}</div>
            </div>
            <div className="ps-card p-4">
              <div className="text-xs text-slate-500">High Urgency</div>
              <div className="text-2xl font-semibold mt-1 text-rose-600">{overview.high_urgency_count}</div>
            </div>
            <div className="ps-card p-4">
              <div className="text-xs text-slate-500">Insights Approved / Total</div>
              <div className="text-2xl font-semibold mt-1">
                {overview.insights_summary.approved} / {overview.insights_summary.total}
              </div>
            </div>
            <div className="ps-card p-4">
              <div className="text-xs text-slate-500">Roadmap Items</div>
              <div className="text-2xl font-semibold mt-1">{overview.roadmap_summary.total}</div>
            </div>
          </div>

          <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
            <div className="ps-card p-5">
              <h2 className="text-base font-semibold mb-4">Sentiment Trend Over Time</h2>
              <div className="h-64">
                {trends && trends.series.length > 0 ? (
                  <ResponsiveContainer width="100%" height="100%">
                    <LineChart data={trends.series}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" vertical={false} />
                      <XAxis dataKey="date" tick={{ fontSize: 11 }} />
                      <YAxis allowDecimals={false} tick={{ fontSize: 11 }} />
                      <Tooltip />
                      <Legend />
                      <Line type="monotone" dataKey="negative" stroke="#e11d48" strokeWidth={2} dot={false} />
                      <Line type="monotone" dataKey="positive" stroke="#10b981" strokeWidth={2} dot={false} />
                      <Line type="monotone" dataKey="neutral" stroke="#64748b" strokeWidth={2} dot={false} />
                    </LineChart>
                  </ResponsiveContainer>
                ) : (
                  <div className="h-full flex items-center justify-center text-sm text-slate-400">No trend data.</div>
                )}
              </div>
            </div>

            <div className="ps-card p-5">
              <h2 className="text-base font-semibold mb-4">Category Distribution</h2>
              <div className="h-64">
                {overview.category_distribution.length > 0 ? (
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={overview.category_distribution} layout="vertical" margin={{ left: 30 }}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" horizontal={false} />
                      <XAxis type="number" allowDecimals={false} tick={{ fontSize: 11 }} />
                      <YAxis type="category" dataKey="name" width={115} tick={{ fontSize: 11 }} />
                      <Tooltip />
                      <Bar dataKey="value" fill="#0d9488" radius={[0, 6, 6, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                ) : (
                  <div className="h-full flex items-center justify-center text-sm text-slate-400">No classifications yet.</div>
                )}
              </div>
            </div>

            <div className="ps-card p-5">
              <h2 className="text-base font-semibold mb-4">Sentiment Breakdown</h2>
              <div className="h-64">
                {overview.sentiment_distribution.length > 0 ? (
                  <ResponsiveContainer width="100%" height="100%">
                    <PieChart>
                      <Pie
                        data={overview.sentiment_distribution}
                        dataKey="value"
                        nameKey="name"
                        cx="50%"
                        cy="50%"
                        innerRadius={52}
                        outerRadius={88}
                        label
                      >
                        {overview.sentiment_distribution.map((_entry, idx) => (
                          <Cell key={idx} fill={COLORS[idx % COLORS.length]} />
                        ))}
                      </Pie>
                      <Tooltip />
                      <Legend />
                    </PieChart>
                  </ResponsiveContainer>
                ) : (
                  <div className="h-full flex items-center justify-center text-sm text-slate-400">No sentiment data yet.</div>
                )}
              </div>
            </div>

            <div className="ps-card p-5">
              <h2 className="text-base font-semibold mb-4">Product Area Breakdown</h2>
              <div className="h-64">
                {overview.product_area_breakdown.length > 0 ? (
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={overview.product_area_breakdown}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" vertical={false} />
                      <XAxis dataKey="name" tick={{ fontSize: 10 }} interval={0} angle={-15} textAnchor="end" height={55} />
                      <YAxis allowDecimals={false} tick={{ fontSize: 11 }} />
                      <Tooltip />
                      <Bar dataKey="value" fill="#0284c7" radius={[6, 6, 0, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                ) : (
                  <div className="h-full flex items-center justify-center text-sm text-slate-400">No feedback records yet.</div>
                )}
              </div>
            </div>
          </div>

          <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
            <div className="ps-card p-5">
              <h2 className="text-base font-semibold mb-3">High-Urgency Issues</h2>
              {overview.high_urgency_issues.length === 0 ? (
                <p className="text-sm text-slate-500">None flagged in this range.</p>
              ) : (
                <ul className="space-y-2.5 text-xs">
                  {overview.high_urgency_issues.map((it) => (
                    <li key={it.id} className="rounded-lg border border-[var(--border-subtle)] p-2.5">
                      <div className="font-medium text-slate-800 dark:text-slate-100">{it.summary}</div>
                      <div className="mt-1 flex gap-2">
                        <Badge tone="red">{it.category}</Badge>
                        <Badge tone="blue">{it.product_area}</Badge>
                      </div>
                    </li>
                  ))}
                </ul>
              )}
            </div>

            <div className="ps-card p-5">
              <h2 className="text-base font-semibold mb-3">Most Requested Features</h2>
              {overview.most_requested_features.length === 0 ? (
                <p className="text-sm text-slate-500">No feature requests classified yet.</p>
              ) : (
                <ul className="space-y-2.5 text-xs">
                  {overview.most_requested_features.map((it) => (
                    <li key={it.id} className="rounded-lg border border-[var(--border-subtle)] p-2.5">
                      <div className="font-medium text-slate-800 dark:text-slate-100">{it.summary}</div>
                      <div className="mt-1 flex gap-2">
                        <Badge tone="teal">{it.product_area}</Badge>
                        <Badge>{it.urgency}</Badge>
                      </div>
                    </li>
                  ))}
                </ul>
              )}
            </div>
          </div>
        </div>
      )}
    </AppShell>
  );
}

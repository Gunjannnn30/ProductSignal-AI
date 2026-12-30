"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import {
  AlertCircle,
  ArrowRight,
  CheckCircle2,
  Layers,
  Lightbulb,
  MessageSquareText,
  Sparkles,
} from "lucide-react";
import {
  Area,
  AreaChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { AppShell } from "@/components/AppShell";
import { useApp } from "@/components/AppContext";
import {
  Badge,
  categoryTone,
  ErrorBanner,
  PageHeader,
  sentimentTone,
  SkeletonCard,
  urgencyTone,
} from "@/components/UI";
import { apiRequest, formatDate } from "@/lib/api";
import { AnalyticsOverview, AnalyticsTrends, FeedbackListResponse } from "@/types";

export default function OverviewPage() {
  const { activeWorkspace } = useApp();
  const [overview, setOverview] = useState<AnalyticsOverview | null>(null);
  const [trends, setTrends] = useState<AnalyticsTrends | null>(null);
  const [recentFeedback, setRecentFeedback] = useState<FeedbackListResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadData = async () => {
    if (!activeWorkspace) return;
    setLoading(true);
    setError(null);
    try {
      const [ov, tr, fb] = await Promise.all([
        apiRequest<AnalyticsOverview>("/analytics/overview"),
        apiRequest<AnalyticsTrends>("/analytics/trends"),
        apiRequest<FeedbackListResponse>("/feedback", { params: { page: 1, page_size: 6 } }),
      ]);
      setOverview(ov);
      setTrends(tr);
      setRecentFeedback(fb);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load overview.");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadData();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [activeWorkspace?.id]);

  return (
    <AppShell>
      <PageHeader
        title="Product Intelligence Overview"
        description={
          activeWorkspace
            ? `Live signals and decision pipeline for ${activeWorkspace.name}`
            : "Workspace summary"
        }
        actions={
          <>
            <Link href="/feedback" className="ps-btn-secondary px-3.5 py-2 text-sm">
              Import feedback
            </Link>
            <Link href="/themes" className="ps-btn-primary px-3.5 py-2 text-sm inline-flex items-center gap-1.5">
              <Sparkles className="h-4 w-4" />
              Run clustering
            </Link>
          </>
        }
      />

      {error && (
        <div className="mb-6">
          <ErrorBanner message={error} onRetry={loadData} />
        </div>
      )}

      {loading ? (
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4 mb-6">
          <SkeletonCard />
          <SkeletonCard />
          <SkeletonCard />
          <SkeletonCard />
        </div>
      ) : overview ? (
        <>
          {/* Summary KPIs */}
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4 mb-6">
            <div className="ps-card p-5">
              <div className="flex items-center justify-between text-sm text-slate-500 dark:text-slate-400">
                <span>Total Feedback</span>
                <MessageSquareText className="h-4 w-4 text-teal-600" />
              </div>
              <div className="mt-2 text-3xl font-semibold tracking-tight">{overview.total_feedback}</div>
              <div className="mt-1 text-xs text-slate-500 dark:text-slate-400">
                {overview.classified_feedback} classified · {overview.unclassified_feedback} pending
              </div>
            </div>

            <div className="ps-card p-5">
              <div className="flex items-center justify-between text-sm text-slate-500 dark:text-slate-400">
                <span>High-Urgency Issues</span>
                <AlertCircle className="h-4 w-4 text-rose-500" />
              </div>
              <div className="mt-2 text-3xl font-semibold tracking-tight text-rose-600 dark:text-rose-400">
                {overview.high_urgency_count}
              </div>
              <div className="mt-1 text-xs text-slate-500 dark:text-slate-400">
                Flagged across active feedback
              </div>
            </div>

            <div className="ps-card p-5">
              <div className="flex items-center justify-between text-sm text-slate-500 dark:text-slate-400">
                <span>Recurring Themes</span>
                <Layers className="h-4 w-4 text-indigo-500" />
              </div>
              <div className="mt-2 text-3xl font-semibold tracking-tight">{overview.theme_count}</div>
              <div className="mt-1 text-xs text-slate-500 dark:text-slate-400">
                Grouped via cosine similarity
              </div>
            </div>

            <div className="ps-card p-5">
              <div className="flex items-center justify-between text-sm text-slate-500 dark:text-slate-400">
                <span>Insights Review</span>
                <Lightbulb className="h-4 w-4 text-amber-500" />
              </div>
              <div className="mt-2 text-3xl font-semibold tracking-tight">
                {overview.insights_summary.approved}
                <span className="text-lg font-normal text-slate-400">
                  {" "}
                  / {overview.insights_summary.total}
                </span>
              </div>
              <div className="mt-1 text-xs text-slate-500 dark:text-slate-400">
                {overview.insights_summary.pending} pending human approval
              </div>
            </div>
          </div>

          {/* Trend chart + Top Themes */}
          <div className="grid grid-cols-1 lg:grid-cols-3 gap-6 mb-6">
            <div className="ps-card p-5 lg:col-span-2">
              <div className="flex items-center justify-between mb-4">
                <div>
                  <h2 className="text-base font-semibold">Feedback Volume Over Time</h2>
                  <p className="text-xs text-slate-500 dark:text-slate-400">
                    Daily customer signal volume from stored workspace records
                  </p>
                </div>
                <Link
                  href="/analytics"
                  className="text-xs font-medium text-teal-600 hover:underline inline-flex items-center gap-1"
                >
                  Full analytics <ArrowRight className="h-3 w-3" />
                </Link>
              </div>
              <div className="h-64 w-full">
                {trends && trends.series.length > 0 ? (
                  <ResponsiveContainer width="100%" height="100%">
                    <AreaChart data={trends.series}>
                      <defs>
                        <linearGradient id="tealGrad" x1="0" y1="0" x2="0" y2="1">
                          <stop offset="5%" stopColor="#0d9488" stopOpacity={0.25} />
                          <stop offset="95%" stopColor="#0d9488" stopOpacity={0.02} />
                        </linearGradient>
                      </defs>
                      <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" vertical={false} />
                      <XAxis dataKey="date" tick={{ fontSize: 11 }} tickLine={false} axisLine={false} />
                      <YAxis allowDecimals={false} tick={{ fontSize: 11 }} tickLine={false} axisLine={false} />
                      <Tooltip />
                      <Area
                        type="monotone"
                        dataKey="total"
                        name="Feedback count"
                        stroke="#0d9488"
                        strokeWidth={2}
                        fill="url(#tealGrad)"
                      />
                    </AreaChart>
                  </ResponsiveContainer>
                ) : (
                  <div className="h-full flex items-center justify-center text-sm text-slate-400">
                    No trend data yet. Import feedback to populate this chart.
                  </div>
                )}
              </div>
            </div>

            <div className="ps-card p-5">
              <div className="flex items-center justify-between mb-4">
                <h2 className="text-base font-semibold">Top Themes</h2>
                <Link href="/themes" className="text-xs font-medium text-teal-600 hover:underline">
                  View all
                </Link>
              </div>
              {overview.top_themes.length === 0 ? (
                <p className="text-sm text-slate-500 py-8 text-center">
                  No themes clustered yet. Run clustering from the Themes page.
                </p>
              ) : (
                <ul className="space-y-3">
                  {overview.top_themes.slice(0, 6).map((theme) => (
                    <li key={theme.id} className="flex items-start justify-between gap-3">
                      <div className="min-w-0">
                        <div className="text-sm font-medium truncate">{theme.name}</div>
                        <div className="text-xs text-slate-500 dark:text-slate-400">
                          {theme.product_area}
                        </div>
                      </div>
                      <Badge tone="teal">{theme.count} items</Badge>
                    </li>
                  ))}
                </ul>
              )}
            </div>
          </div>

          {/* Recent Feedback + Pending Approvals / Roadmap */}
          <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
            <div className="ps-card p-5 lg:col-span-2 overflow-hidden">
              <div className="flex items-center justify-between mb-4">
                <h2 className="text-base font-semibold">Recent Feedback</h2>
                <Link href="/feedback" className="text-xs font-medium text-teal-600 hover:underline">
                  Manage all
                </Link>
              </div>
              {recentFeedback && recentFeedback.items.length > 0 ? (
                <div className="overflow-x-auto">
                  <table className="w-full text-sm text-left">
                    <thead className="text-xs uppercase text-slate-500 border-b border-[var(--border-subtle)]">
                      <tr>
                        <th className="pb-2 pr-4 font-medium">Feedback</th>
                        <th className="pb-2 pr-4 font-medium">Category</th>
                        <th className="pb-2 pr-4 font-medium">Sentiment</th>
                        <th className="pb-2 pr-4 font-medium">Urgency</th>
                        <th className="pb-2 font-medium">Date</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-[var(--border-subtle)]">
                      {recentFeedback.items.map((item) => (
                        <tr key={item.id}>
                          <td className="py-3 pr-4 max-w-xs">
                            <div className="truncate font-medium">{item.feedback_text}</div>
                            <div className="text-xs text-slate-500">{item.source} · {item.product_area}</div>
                          </td>
                          <td className="py-3 pr-4">
                            {item.classification ? (
                              <Badge tone={categoryTone(item.classification.category)}>
                                {item.classification.category}
                              </Badge>
                            ) : (
                              <Badge>Unclassified</Badge>
                            )}
                          </td>
                          <td className="py-3 pr-4">
                            {item.classification ? (
                              <Badge tone={sentimentTone(item.classification.sentiment)}>
                                {item.classification.sentiment}
                              </Badge>
                            ) : (
                              "—"
                            )}
                          </td>
                          <td className="py-3 pr-4">
                            {item.classification ? (
                              <Badge tone={urgencyTone(item.classification.urgency)}>
                                {item.classification.urgency}
                              </Badge>
                            ) : (
                              "—"
                            )}
                          </td>
                          <td className="py-3 text-xs text-slate-500 whitespace-nowrap">
                            {formatDate(item.feedback_date)}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              ) : (
                <p className="text-sm text-slate-500 py-8 text-center">
                  No feedback imported yet.
                </p>
              )}
            </div>

            <div className="ps-card p-5 space-y-5">
              <div>
                <h2 className="text-base font-semibold mb-2">Pending Approvals</h2>
                <div className="rounded-lg border border-amber-200 bg-amber-50/70 p-4 dark:border-amber-800 dark:bg-amber-950/30">
                  <div className="text-2xl font-semibold text-amber-900 dark:text-amber-100">
                    {overview.insights_summary.pending}
                  </div>
                  <p className="text-xs text-amber-800/80 dark:text-amber-200/80 mt-0.5">
                    Insights awaiting human PM review before PRD creation
                  </p>
                  <Link
                    href="/insights"
                    className="mt-3 inline-flex items-center gap-1 text-xs font-semibold text-teal-700 hover:underline dark:text-teal-300"
                  >
                    Review insights <ArrowRight className="h-3 w-3" />
                  </Link>
                </div>
              </div>

              <div>
                <h2 className="text-base font-semibold mb-2">Roadmap Progress</h2>
                <div className="space-y-2 text-sm">
                  <div className="flex items-center justify-between">
                    <span className="text-slate-600 dark:text-slate-300">Now</span>
                    <Badge tone="teal">{overview.roadmap_summary.now}</Badge>
                  </div>
                  <div className="flex items-center justify-between">
                    <span className="text-slate-600 dark:text-slate-300">Next</span>
                    <Badge tone="blue">{overview.roadmap_summary.next}</Badge>
                  </div>
                  <div className="flex items-center justify-between">
                    <span className="text-slate-600 dark:text-slate-300">Later</span>
                    <Badge>{overview.roadmap_summary.later}</Badge>
                  </div>
                  <div className="pt-2 border-t border-[var(--border-subtle)] flex items-center gap-1.5 text-xs text-slate-500">
                    <CheckCircle2 className="h-3.5 w-3.5 text-emerald-600" />
                    {overview.roadmap_summary.completed} completed · {overview.roadmap_summary.in_progress} in progress
                  </div>
                </div>
                <Link
                  href="/roadmap"
                  className="mt-3 inline-flex items-center gap-1 text-xs font-semibold text-teal-600 hover:underline"
                >
                  Open roadmap <ArrowRight className="h-3 w-3" />
                </Link>
              </div>
            </div>
          </div>
        </>
      ) : null}
    </AppShell>
  );
}

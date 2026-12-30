"use client";

import React, { useEffect, useState } from "react";
import { Download, Plus, Sparkles, Trash2, Upload, X } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { useApp } from "@/components/AppContext";
import {
  Badge,
  categoryTone,
  ConfirmDialog,
  EmptyState,
  ErrorBanner,
  PageHeader,
  sentimentTone,
  SkeletonCard,
  urgencyTone,
} from "@/components/UI";
import { API_BASE_URL, apiRequest, formatDate } from "@/lib/api";
import {
  AIJob,
  CSVImportResponse,
  FeedbackItem,
  FeedbackListResponse,
} from "@/types";

const CATEGORIES = [
  "Bug",
  "Feature request",
  "Usability issue",
  "Performance issue",
  "General feedback",
  "Other",
];
const SENTIMENTS = ["Positive", "Neutral", "Negative", "Mixed"];
const URGENCIES = ["Low", "Medium", "High", "Needs review"];
const SOURCES = ["Support ticket", "Survey", "App review", "Interview", "Manual entry"];

export default function FeedbackPage() {
  const { activeWorkspace, toast } = useApp();
  const [data, setData] = useState<FeedbackListResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [search, setSearch] = useState("");
  const [category, setCategory] = useState("");
  const [sentiment, setSentiment] = useState("");
  const [urgency, setUrgency] = useState("");
  const [source, setSource] = useState("");
  const [page, setPage] = useState(1);

  const [showAdd, setShowAdd] = useState(false);
  const [newText, setNewText] = useState("");
  const [newSource, setNewSource] = useState("Manual entry");
  const [newArea, setNewArea] = useState("General");
  const [newCustomer, setNewCustomer] = useState("");

  const [showImport, setShowImport] = useState(false);
  const [csvFile, setCsvFile] = useState<File | null>(null);
  const [previewResult, setPreviewResult] = useState<CSVImportResponse | null>(null);
  const [importing, setImporting] = useState(false);

  const [classifying, setClassifying] = useState(false);
  const [selected, setSelected] = useState<FeedbackItem | null>(null);
  const [editCat, setEditCat] = useState("");
  const [editSent, setEditSent] = useState("");
  const [editUrg, setEditUrg] = useState("");
  const [deleteTarget, setDeleteTarget] = useState<FeedbackItem | null>(null);

  const load = async () => {
    if (!activeWorkspace) return;
    setLoading(true);
    setError(null);
    try {
      const res = await apiRequest<FeedbackListResponse>("/feedback", {
        params: { search, category, sentiment, urgency, source, page, page_size: 20 },
      });
      setData(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load feedback.");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [activeWorkspace?.id, category, sentiment, urgency, source, page]);

  const handleAdd = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await apiRequest<FeedbackItem>("/feedback", {
        method: "POST",
        body: JSON.stringify({
          feedback_text: newText,
          source: newSource,
          product_area: newArea,
          customer_id: newCustomer || null,
        }),
      });
      toast("Feedback item added.");
      setNewText("");
      setNewCustomer("");
      setShowAdd(false);
      load();
    } catch (err) {
      toast(err instanceof Error ? err.message : "Could not add feedback.", "error");
    }
  };

  const handleCsvPreview = async () => {
    if (!csvFile) return;
    setImporting(true);
    try {
      const form = new FormData();
      form.append("file", csvFile);
      const res = await apiRequest<CSVImportResponse>("/feedback/import", {
        method: "POST",
        params: { dry_run: true },
        body: form,
      });
      setPreviewResult(res);
    } catch (err) {
      toast(err instanceof Error ? err.message : "CSV preview failed.", "error");
    } finally {
      setImporting(false);
    }
  };

  const handleCsvCommit = async () => {
    if (!csvFile) return;
    setImporting(true);
    try {
      const form = new FormData();
      form.append("file", csvFile);
      const res = await apiRequest<CSVImportResponse>("/feedback/import", {
        method: "POST",
        body: form,
      });
      toast(`Imported ${res.imported_count} items (${res.duplicate_count} duplicates skipped).`);
      setPreviewResult(null);
      setCsvFile(null);
      setShowImport(false);
      load();
    } catch (err) {
      toast(err instanceof Error ? err.message : "CSV import failed.", "error");
    } finally {
      setImporting(false);
    }
  };

  const handleRunClassification = async () => {
    setClassifying(true);
    try {
      const job = await apiRequest<AIJob>("/classifications/run", {
        method: "POST",
        body: JSON.stringify({ only_unclassified: true, sync: true }),
      });
      toast(`Classified ${job.processed_items} item(s)${job.failed_items ? `, ${job.failed_items} failed` : ""}.`);
      load();
    } catch (err) {
      toast(err instanceof Error ? err.message : "Classification failed.", "error");
    } finally {
      setClassifying(false);
    }
  };

  const openDetail = (item: FeedbackItem) => {
    setSelected(item);
    setEditCat(item.classification?.category || "Other");
    setEditSent(item.classification?.sentiment || "Neutral");
    setEditUrg(item.classification?.urgency || "Needs review");
  };

  const handleCorrection = async () => {
    if (!selected) return;
    try {
      await apiRequest(`/feedback/${selected.id}/classification`, {
        method: "PATCH",
        body: JSON.stringify({
          category: editCat,
          sentiment: editSent,
          urgency: editUrg,
          review_status: "corrected",
        }),
      });
      toast("Classification updated and recorded as human correction.");
      setSelected(null);
      load();
    } catch (err) {
      toast(err instanceof Error ? err.message : "Update failed.", "error");
    }
  };

  const handleDelete = async () => {
    if (!deleteTarget) return;
    try {
      await apiRequest(`/feedback/${deleteTarget.id}`, { method: "DELETE" });
      toast("Feedback deleted.");
      setDeleteTarget(null);
      if (selected?.id === deleteTarget.id) setSelected(null);
      load();
    } catch (err) {
      toast(err instanceof Error ? err.message : "Delete failed.", "error");
    }
  };

  const clearFilters = () => {
    setSearch("");
    setCategory("");
    setSentiment("");
    setUrgency("");
    setSource("");
    setPage(1);
  };

  return (
    <AppShell>
      <PageHeader
        title="Customer Feedback"
        description="Import CSVs, add manual notes, classify feedback with AI, and correct predictions."
        actions={
          <>
            <a
              href={`${API_BASE_URL}/api/v1/feedback/sample-csv`}
              className="ps-btn-secondary px-3 py-2 text-sm inline-flex items-center gap-1.5"
            >
              <Download className="h-4 w-4" /> Sample CSV
            </a>
            <button
              onClick={() => setShowImport(true)}
              className="ps-btn-secondary px-3 py-2 text-sm inline-flex items-center gap-1.5"
            >
              <Upload className="h-4 w-4" /> Import CSV
            </button>
            <button
              onClick={() => setShowAdd(true)}
              className="ps-btn-secondary px-3 py-2 text-sm inline-flex items-center gap-1.5"
            >
              <Plus className="h-4 w-4" /> Add entry
            </button>
            <button
              onClick={handleRunClassification}
              disabled={classifying}
              className="ps-btn-primary px-3.5 py-2 text-sm inline-flex items-center gap-1.5"
            >
              <Sparkles className="h-4 w-4" />
              {classifying ? "Classifying..." : "Classify new"}
            </button>
          </>
        }
      />

      {error && <div className="mb-4"><ErrorBanner message={error} onRetry={load} /></div>}

      {/* Filter bar */}
      <div className="ps-card p-4 mb-5 flex flex-wrap gap-3 items-center">
        <form
          onSubmit={(e) => {
            e.preventDefault();
            setPage(1);
            load();
          }}
          className="flex gap-2 flex-1 min-w-[200px]"
        >
          <input
            type="search"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search feedback text, ID, or area..."
            className="ps-input w-full px-3 py-1.5 text-sm"
          />
          <button type="submit" className="ps-btn-secondary px-3 py-1.5 text-sm">
            Search
          </button>
        </form>
        <select value={category} onChange={(e) => { setCategory(e.target.value); setPage(1); }} className="ps-input px-2.5 py-1.5 text-sm" aria-label="Filter by category">
          <option value="">All categories</option>
          {CATEGORIES.map((c) => <option key={c} value={c}>{c}</option>)}
        </select>
        <select value={sentiment} onChange={(e) => { setSentiment(e.target.value); setPage(1); }} className="ps-input px-2.5 py-1.5 text-sm" aria-label="Filter by sentiment">
          <option value="">All sentiments</option>
          {SENTIMENTS.map((s) => <option key={s} value={s}>{s}</option>)}
        </select>
        <select value={urgency} onChange={(e) => { setUrgency(e.target.value); setPage(1); }} className="ps-input px-2.5 py-1.5 text-sm" aria-label="Filter by urgency">
          <option value="">All urgencies</option>
          {URGENCIES.map((u) => <option key={u} value={u}>{u}</option>)}
        </select>
        <select value={source} onChange={(e) => { setSource(e.target.value); setPage(1); }} className="ps-input px-2.5 py-1.5 text-sm" aria-label="Filter by source">
          <option value="">All sources</option>
          {SOURCES.map((s) => <option key={s} value={s}>{s}</option>)}
        </select>
        {(search || category || sentiment || urgency || source) && (
          <button onClick={clearFilters} className="text-xs font-medium text-teal-600 hover:underline">
            Clear filters
          </button>
        )}
      </div>

      {/* Table */}
      {loading ? (
        <SkeletonCard className="h-72" />
      ) : !data || data.items.length === 0 ? (
        <EmptyState
          title="No feedback found"
          description="Upload a CSV file, add a manual feedback entry, or clear active search filters."
          action={
            <button onClick={() => setShowImport(true)} className="ps-btn-primary px-4 py-2 text-sm">
              Import feedback CSV
            </button>
          }
        />
      ) : (
        <div className="ps-card overflow-hidden">
          <div className="overflow-x-auto">
            <table className="w-full text-sm text-left">
              <thead className="bg-[var(--bg-subtle)] text-xs uppercase text-slate-500 border-b border-[var(--border-subtle)]">
                <tr>
                  <th className="px-4 py-3 font-medium">Feedback</th>
                  <th className="px-4 py-3 font-medium">Source / Area</th>
                  <th className="px-4 py-3 font-medium">Category</th>
                  <th className="px-4 py-3 font-medium">Sentiment</th>
                  <th className="px-4 py-3 font-medium">Urgency</th>
                  <th className="px-4 py-3 font-medium">Date</th>
                  <th className="px-4 py-3 font-medium text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[var(--border-subtle)]">
                {data.items.map((item) => (
                  <tr
                    key={item.id}
                    className="hover:bg-slate-50/70 dark:hover:bg-slate-800/40 cursor-pointer"
                    onClick={() => openDetail(item)}
                  >
                    <td className="px-4 py-3 max-w-md">
                      <div className="line-clamp-2 font-medium text-slate-900 dark:text-slate-100">
                        {item.feedback_text}
                      </div>
                      <div className="mt-0.5 text-xs text-slate-500 flex items-center gap-2">
                        {item.external_id && <span className="font-mono">{item.external_id}</span>}
                        {item.is_synthetic && <Badge tone="amber">Synthetic</Badge>}
                        {item.classification?.human_corrected && <Badge tone="teal">Corrected</Badge>}
                      </div>
                    </td>
                    <td className="px-4 py-3 text-xs text-slate-600 dark:text-slate-300 whitespace-nowrap">
                      <div className="font-medium">{item.source}</div>
                      <div className="text-slate-400">{item.product_area}</div>
                    </td>
                    <td className="px-4 py-3">
                      {item.classification ? (
                        <Badge tone={categoryTone(item.classification.category)}>
                          {item.classification.category}
                        </Badge>
                      ) : (
                        <Badge>Unclassified</Badge>
                      )}
                    </td>
                    <td className="px-4 py-3">
                      {item.classification ? (
                        <Badge tone={sentimentTone(item.classification.sentiment)}>
                          {item.classification.sentiment}
                        </Badge>
                      ) : (
                        "—"
                      )}
                    </td>
                    <td className="px-4 py-3">
                      {item.classification ? (
                        <Badge tone={urgencyTone(item.classification.urgency)}>
                          {item.classification.urgency}
                        </Badge>
                      ) : (
                        "—"
                      )}
                    </td>
                    <td className="px-4 py-3 text-xs text-slate-500 whitespace-nowrap">
                      {formatDate(item.feedback_date)}
                    </td>
                    <td className="px-4 py-3 text-right" onClick={(e) => e.stopPropagation()}>
                      <button
                        onClick={() => setDeleteTarget(item)}
                        className="rounded p-1.5 text-slate-400 hover:bg-rose-50 hover:text-rose-600"
                        aria-label="Delete feedback"
                      >
                        <Trash2 className="h-4 w-4" />
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <div className="flex items-center justify-between border-t border-[var(--border-subtle)] px-4 py-3 text-xs text-slate-500">
            <span>
              Showing {data.items.length} of {data.total} records (page {data.page})
            </span>
            <div className="flex gap-2">
              <button
                disabled={page <= 1}
                onClick={() => setPage((p) => p - 1)}
                className="ps-btn-secondary px-3 py-1 disabled:opacity-40"
              >
                Previous
              </button>
              <button
                disabled={page * data.page_size >= data.total}
                onClick={() => setPage((p) => p + 1)}
                className="ps-btn-secondary px-3 py-1 disabled:opacity-40"
              >
                Next
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Manual Add Modal */}
      {showAdd && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4" role="dialog" aria-modal="true">
          <div className="ps-card w-full max-w-lg p-6 shadow-xl">
            <div className="flex items-center justify-between mb-4">
              <h3 className="text-lg font-semibold">Add Customer Feedback</h3>
              <button onClick={() => setShowAdd(false)} aria-label="Close"><X className="h-5 w-5" /></button>
            </div>
            <form onSubmit={handleAdd} className="space-y-4">
              <div>
                <label className="block text-sm font-medium mb-1">Feedback text</label>
                <textarea
                  required
                  minLength={5}
                  rows={4}
                  value={newText}
                  onChange={(e) => setNewText(e.target.value)}
                  placeholder="Describe the customer quote or support note..."
                  className="ps-input w-full p-3 text-sm"
                />
              </div>
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                <div>
                  <label className="block text-sm font-medium mb-1">Source</label>
                  <select value={newSource} onChange={(e) => setNewSource(e.target.value)} className="ps-input w-full px-3 py-2 text-sm">
                    {SOURCES.map((s) => <option key={s} value={s}>{s}</option>)}
                  </select>
                </div>
                <div>
                  <label className="block text-sm font-medium mb-1">Product area</label>
                  <input value={newArea} onChange={(e) => setNewArea(e.target.value)} className="ps-input w-full px-3 py-2 text-sm" />
                </div>
              </div>
              <div>
                <label className="block text-sm font-medium mb-1">Customer ID (optional)</label>
                <input value={newCustomer} onChange={(e) => setNewCustomer(e.target.value)} placeholder="cust_123" className="ps-input w-full px-3 py-2 text-sm" />
              </div>
              <div className="flex justify-end gap-2">
                <button type="button" onClick={() => setShowAdd(false)} className="ps-btn-secondary px-4 py-2 text-sm">Cancel</button>
                <button type="submit" className="ps-btn-primary px-4 py-2 text-sm">Save feedback</button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* CSV Import Modal */}
      {showImport && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4" role="dialog" aria-modal="true">
          <div className="ps-card w-full max-w-2xl max-h-[85vh] overflow-y-auto p-6 shadow-xl">
            <div className="flex items-center justify-between mb-4">
              <h3 className="text-lg font-semibold">Import Feedback CSV</h3>
              <button onClick={() => setShowImport(false)} aria-label="Close"><X className="h-5 w-5" /></button>
            </div>
            <p className="text-sm text-slate-500 mb-3">
              Required column: <code>feedback_text</code>. Recommended: <code>feedback_id</code>, <code>customer_id</code>, <code>source</code>, <code>created_at</code>, <code>product_area</code>.
              Spreadsheet formulas are neutralized and duplicates are skipped automatically.
            </p>
            <input
              type="file"
              accept=".csv"
              onChange={(e) => {
                setCsvFile(e.target.files?.[0] || null);
                setPreviewResult(null);
              }}
              className="ps-input w-full p-2 text-sm"
            />
            <div className="mt-4 flex gap-2">
              <button
                onClick={handleCsvPreview}
                disabled={!csvFile || importing}
                className="ps-btn-secondary px-4 py-2 text-sm"
              >
                {importing ? "Validating..." : "Preview & validate"}
              </button>
              <button
                onClick={handleCsvCommit}
                disabled={!csvFile || importing}
                className="ps-btn-primary px-4 py-2 text-sm"
              >
                Import records
              </button>
            </div>

            {previewResult && (
              <div className="mt-5 space-y-3">
                <div className="flex flex-wrap gap-2 text-xs">
                  <Badge tone="emerald">{previewResult.valid_rows} valid</Badge>
                  <Badge tone="amber">{previewResult.duplicate_count} duplicates</Badge>
                  <Badge tone="red">{previewResult.error_count} errors</Badge>
                </div>
                {previewResult.errors.length > 0 && (
                  <div className="rounded-lg border border-rose-200 bg-rose-50 p-3 text-xs text-rose-800 space-y-1">
                    {previewResult.errors.slice(0, 5).map((e, i) => <div key={i}>{e}</div>)}
                  </div>
                )}
                <div className="overflow-x-auto border border-[var(--border-subtle)] rounded-lg">
                  <table className="w-full text-xs text-left">
                    <thead className="bg-[var(--bg-subtle)]">
                      <tr>
                        <th className="p-2">Row</th>
                        <th className="p-2">Status</th>
                        <th className="p-2">Source</th>
                        <th className="p-2">Feedback</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-[var(--border-subtle)]">
                      {previewResult.preview.slice(0, 10).map((r) => (
                        <tr key={r.row_number}>
                          <td className="p-2">{r.row_number}</td>
                          <td className="p-2">
                            <Badge tone={r.status === "valid" ? "emerald" : r.status === "duplicate" ? "amber" : "red"}>
                              {r.status}
                            </Badge>
                          </td>
                          <td className="p-2">{r.source}</td>
                          <td className="p-2 max-w-xs truncate">{r.feedback_text}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>
            )}
          </div>
        </div>
      )}

      {/* Detail / Correction Drawer */}
      {selected && (
        <div className="fixed inset-0 z-50 flex justify-end bg-slate-900/40" onClick={() => setSelected(null)}>
          <div
            className="w-full max-w-md bg-[var(--bg-surface)] h-full overflow-y-auto p-6 shadow-2xl border-l border-[var(--border-subtle)]"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="flex items-center justify-between mb-4">
              <h3 className="text-lg font-semibold">Feedback Detail</h3>
              <button onClick={() => setSelected(null)} aria-label="Close"><X className="h-5 w-5" /></button>
            </div>
            <div className="space-y-4 text-sm">
              <div className="rounded-lg bg-[var(--bg-subtle)] p-3.5 text-slate-800 dark:text-slate-100">
                {selected.feedback_text}
              </div>
              <div className="grid grid-cols-2 gap-2 text-xs text-slate-500">
                <div><span className="font-medium text-slate-700 dark:text-slate-300">Source:</span> {selected.source}</div>
                <div><span className="font-medium text-slate-700 dark:text-slate-300">Area:</span> {selected.product_area}</div>
                <div><span className="font-medium text-slate-700 dark:text-slate-300">Customer:</span> {selected.customer_id || "—"}</div>
                <div><span className="font-medium text-slate-700 dark:text-slate-300">Date:</span> {formatDate(selected.feedback_date)}</div>
              </div>

              {selected.classification ? (
                <div className="border-t border-[var(--border-subtle)] pt-4 space-y-3">
                  <div className="flex items-center justify-between">
                    <h4 className="font-semibold">AI Classification</h4>
                    {selected.classification.is_demo_output && <Badge tone="amber">Demo Output</Badge>}
                  </div>
                  <div className="text-xs text-slate-500">
                    Model: <code>{selected.classification.model_name}</code> · Prompt: <code>{selected.classification.prompt_version}</code>
                  </div>
                  <p className="text-xs bg-teal-50/70 dark:bg-teal-950/30 border border-teal-200 dark:border-teal-800 rounded-md p-2.5">
                    <span className="font-semibold">Evidence excerpt:</span> “{selected.classification.evidence_excerpt}”
                  </p>
                  <div className="space-y-2.5">
                    <div>
                      <label className="block text-xs font-medium mb-1">Category</label>
                      <select value={editCat} onChange={(e) => setEditCat(e.target.value)} className="ps-input w-full px-2.5 py-1.5 text-sm">
                        {CATEGORIES.map((c) => <option key={c} value={c}>{c}</option>)}
                      </select>
                    </div>
                    <div>
                      <label className="block text-xs font-medium mb-1">Sentiment</label>
                      <select value={editSent} onChange={(e) => setEditSent(e.target.value)} className="ps-input w-full px-2.5 py-1.5 text-sm">
                        {SENTIMENTS.map((s) => <option key={s} value={s}>{s}</option>)}
                      </select>
                    </div>
                    <div>
                      <label className="block text-xs font-medium mb-1">Urgency</label>
                      <select value={editUrg} onChange={(e) => setEditUrg(e.target.value)} className="ps-input w-full px-2.5 py-1.5 text-sm">
                        {URGENCIES.map((u) => <option key={u} value={u}>{u}</option>)}
                      </select>
                    </div>
                    <button onClick={handleCorrection} className="ps-btn-primary w-full py-2 text-sm">
                      Save human correction
                    </button>
                  </div>
                </div>
              ) : (
                <p className="text-xs text-slate-500 border-t border-[var(--border-subtle)] pt-4">
                  Not classified yet. Click &ldquo;Classify new&rdquo; above to run AI classification.
                </p>
              )}
            </div>
          </div>
        </div>
      )}

      <ConfirmDialog
        open={Boolean(deleteTarget)}
        title="Delete feedback record?"
        description="This permanently removes the feedback item and its classification from this workspace."
        confirmLabel="Delete"
        destructive
        onConfirm={handleDelete}
        onCancel={() => setDeleteTarget(null)}
      />
    </AppShell>
  );
}

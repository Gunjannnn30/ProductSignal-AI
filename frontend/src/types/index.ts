export interface User {
  id: string;
  email: string;
  full_name: string;
  is_active: boolean;
  created_at: string;
}

export interface Workspace {
  id: string;
  name: string;
  slug: string;
  description: string;
  is_demo: boolean;
  role: string;
  allow_external_ai: boolean;
  ai_provider_override: string | null;
  created_at: string;
}

export interface MeResponse {
  user: User;
  workspaces: Workspace[];
  csrf_token: string;
  ai_provider: string;
  ai_model: string;
  embedding_model: string;
  langfuse_enabled: boolean;
  database_dialect: string;
}

export interface Classification {
  id: string;
  feedback_id: string;
  category: string;
  sentiment: string;
  product_area: string;
  urgency: string;
  summary: string;
  evidence_excerpt: string;
  review_status: string;
  model_name: string;
  prompt_version: string;
  is_demo_output: boolean;
  human_corrected: boolean;
  updated_at: string;
}

export interface FeedbackItem {
  id: string;
  workspace_id: string;
  external_id: string | null;
  customer_id: string | null;
  customer_segment: string | null;
  feedback_text: string;
  source: string;
  product_area: string;
  feedback_date: string;
  is_synthetic: boolean;
  has_embedding: boolean;
  classification: Classification | null;
  theme_ids: string[];
  created_at: string;
}

export interface FeedbackListResponse {
  items: FeedbackItem[];
  total: number;
  page: number;
  page_size: number;
}

export interface CSVPreviewRow {
  row_number: number;
  feedback_id: string | null;
  customer_id: string | null;
  feedback_text: string;
  source: string;
  product_area: string;
  created_at: string | null;
  status: "valid" | "duplicate" | "error";
  error: string | null;
}

export interface CSVImportResponse {
  batch_id: string | null;
  total_rows: number;
  valid_rows: number;
  imported_count: number;
  duplicate_count: number;
  error_count: number;
  preview: CSVPreviewRow[];
  errors: string[];
}

export interface ThemeFeedbackItem {
  id: string;
  feedback_text: string;
  source: string;
  product_area: string;
  feedback_date: string;
  similarity_score: number | null;
  is_representative: boolean;
  category: string | null;
  sentiment: string | null;
  urgency: string | null;
}

export interface ThemeItem {
  id: string;
  workspace_id: string;
  name: string;
  description: string;
  product_area: string;
  similarity_threshold: number;
  clustering_method: string;
  is_manual: boolean;
  feedback_count: number;
  first_seen_at: string | null;
  last_seen_at: string | null;
  supporting_feedback_ids: string[];
  representative_feedback: ThemeFeedbackItem[];
  created_at: string;
}

export interface InsightEvidence {
  id: string;
  feedback_id: string;
  excerpt: string;
  source: string | null;
  feedback_text: string | null;
  feedback_date: string | null;
}

export interface InsightItem {
  id: string;
  workspace_id: string;
  theme_id: string | null;
  theme_name: string | null;
  title: string;
  problem_statement: string;
  observed_facts: string;
  ai_suggestion: string;
  affected_segment: string;
  evidence_count: number;
  evidence_coverage: string;
  confidence_label: string;
  status: "pending" | "approved" | "rejected";
  review_note: string;
  is_demo_output: boolean;
  model_name: string;
  prompt_version: string;
  reviewed_at: string | null;
  evidence_items: InsightEvidence[];
  created_at: string;
  updated_at: string;
}

export interface RICEScore {
  id: string;
  feature_id: string;
  reach: number;
  impact: number;
  confidence: number;
  effort: number;
  score: number;
  assumptions: string;
  rationale: string;
  is_ai_estimate: boolean;
  created_at: string;
}

export interface FeatureProposal {
  id: string;
  workspace_id: string;
  insight_id: string | null;
  insight_title: string | null;
  title: string;
  description: string;
  product_area: string;
  status: string;
  latest_rice_score: number | null;
  rice_scores: RICEScore[];
  created_at: string;
  updated_at: string;
}

export interface PRDItem {
  id: string;
  workspace_id: string;
  insight_id: string | null;
  feature_id: string | null;
  title: string;
  status: string;
  current_version: number;
  sections: Record<string, string>;
  linked_feedback_ids: string[];
  linked_evidence: Array<{
    id: string;
    source: string;
    product_area: string;
    excerpt: string;
    feedback_date: string;
  }>;
  is_ai_generated: boolean;
  is_demo_output: boolean;
  model_name: string;
  prompt_version: string;
  approved_at: string | null;
  created_at: string;
  updated_at: string;
}

export interface PRDVersion {
  id: string;
  prd_id: string;
  version_number: number;
  title: string;
  sections: Record<string, string>;
  change_summary: string;
  created_at: string;
}

export interface RoadmapItem {
  id: string;
  workspace_id: string;
  insight_id: string | null;
  insight_title: string | null;
  feature_id: string | null;
  feature_title: string | null;
  title: string;
  description: string;
  stage: "now" | "next" | "later";
  position: number;
  priority_score: number | null;
  owner: string;
  status: string;
  dependencies: string;
  target_period: string;
  rationale: string;
  created_at: string;
  updated_at: string;
}

export interface AnalyticsOverview {
  total_feedback: number;
  classified_feedback: number;
  unclassified_feedback: number;
  high_urgency_count: number;
  theme_count: number;
  category_distribution: Array<{ name: string; value: number }>;
  sentiment_distribution: Array<{ name: string; value: number }>;
  urgency_distribution: Array<{ name: string; value: number }>;
  product_area_breakdown: Array<{ name: string; value: number }>;
  source_breakdown: Array<{ name: string; value: number }>;
  top_themes: Array<{ id: string; name: string; product_area: string; count: number }>;
  high_urgency_issues: Array<{
    id: string;
    summary: string;
    product_area: string;
    source: string;
    category: string;
    feedback_date: string;
  }>;
  most_requested_features: Array<{
    id: string;
    summary: string;
    product_area: string;
    urgency: string;
    feedback_date: string;
  }>;
  insights_summary: { pending: number; approved: number; rejected: number; total: number };
  roadmap_summary: {
    now: number;
    next: number;
    later: number;
    completed: number;
    in_progress: number;
    planned: number;
    total: number;
  };
}

export interface AnalyticsTrends {
  series: Array<{
    date: string;
    total: number;
    positive: number;
    negative: number;
    neutral: number;
    mixed: number;
  }>;
}

export interface AIJob {
  id: string;
  job_type: string;
  status: string;
  attempts: number;
  total_items: number;
  processed_items: number;
  failed_items: number;
  error_message: string | null;
  result_summary: Record<string, unknown>;
  created_at: string;
  completed_at: string | null;
}

export interface AIOpsMetrics {
  prompt_version: string;
  configured_provider: string;
  configured_model: string;
  langfuse_enabled: boolean;
  trace_sample_size: number;
  processing_success_rate: number | null;
  failed_trace_count: number;
  avg_latency_ms: number | null;
  p95_latency_ms: number | null;
  total_input_tokens: number | null;
  total_output_tokens: number | null;
  estimated_cost_usd: number | null;
  classification_sample_size: number;
  human_correction_count: number;
  human_correction_rate: number | null;
  failed_jobs_count: number;
  evaluation: {
    available: boolean;
    accuracy: number | null;
    macro_f1: number | null;
    sample_size: number | null;
    provider: string | null;
    generated_at: string | null;
  };
  recent_jobs: AIJob[];
  recent_traces: Array<{
    id: string;
    operation: string;
    provider: string;
    model_name: string;
    prompt_version: string;
    status: string;
    latency_ms: number;
    input_tokens: number | null;
    output_tokens: number | null;
    estimated_cost_usd: number | null;
    error_type: string | null;
    created_at: string;
  }>;
}

export interface WorkspaceMember {
  id: string;
  user_id: string;
  email: string;
  full_name: string;
  role: string;
  created_at: string;
}

export const PRD_SECTIONS: Array<{ key: string; label: string }> = [
  { key: "product_overview", label: "1. Product overview" },
  { key: "problem_statement", label: "2. Problem statement" },
  { key: "target_users", label: "3. Target users" },
  { key: "evidence_and_assumptions", label: "4. Evidence and assumptions" },
  { key: "goals", label: "5. Goals" },
  { key: "non_goals", label: "6. Non-goals" },
  { key: "user_stories", label: "7. User stories" },
  { key: "functional_requirements", label: "8. Functional requirements" },
  { key: "non_functional_requirements", label: "9. Non-functional requirements" },
  { key: "acceptance_criteria", label: "10. Acceptance criteria" },
  { key: "success_metrics", label: "11. Success metrics" },
  { key: "risks_and_dependencies", label: "12. Risks and dependencies" },
  { key: "open_questions", label: "13. Open questions" },
  { key: "proposed_rollout", label: "14. Proposed rollout" },
];

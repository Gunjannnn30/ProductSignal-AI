# Product Metrics Framework

> All metrics below are **definitions for production/pilot measurement**. No fabricated live user numbers are claimed.

| Metric | Definition | Formula | Event Source | Interpretation | Limitations |
|---|---|---|---|---|---|
| **Activation Rate** | % of new workspaces completing the core loop (import ≥ 1 feedback, classify, create ≥ 1 insight or PRD) within 7 days. | `(Activated workspaces / New workspaces) × 100` | `audit_events` (`feedback.csv_imported` or `feedback.created`, `insights.generated`) | Measures whether onboarding successfully delivers value. | Low sample size early on; demo workspaces must be excluded. |
| **Time to First Insight** | Median elapsed time from workspace creation to first generated insight. | `median(t_first_insight - t_workspace_created)` | `workspaces.created_at`, `insights.created_at` | Captures friction in CSV formatting and pipeline setup. | Skewed if users create workspaces and return days later. |
| **Insight Approval Rate** | Share of reviewed insights approved by humans vs. rejected. | `(Approved / (Approved + Rejected)) × 100` | `insights.status`, `audit_events` | Proxy for perceived insight usefulness and evidence quality. | Rubber-stamping inflates rate; track alongside edit rate. |
| **Weekly Active Workspaces (WAW)** | Distinct non-demo workspaces performing ≥ 1 write action in a rolling 7-day window. | `count(distinct workspace_id)` with events in 7d | `audit_events` | Core retention and habit signal. | Small B2B teams may only triage biweekly. |
| **Repeat Usage (W2 Retention)** | % of activated workspaces returning in Week 2. | `(W1 activated active in W2 / W1 activated) × 100` | `audit_events` | Distinguishes curiosity trials from ongoing workflow adoption. | Requires multi-week cohort tracking. |
| **PRD Completion Rate** | % of generated PRD drafts that get edited and explicitly approved by a human. | `(Approved PRDs / Generated PRDs) × 100` | `prds.status`, `prd_versions` | Indicates whether AI drafts reduce blank-page effort usefully. | Some teams export Markdown to Notion before marking approved. |
| **Human Correction Rate** | Share of AI classifications overridden by a human reviewer. | `(Corrected classifications / Total classifications) × 100` | `classifications.human_corrected` | Direct real-world AI quality feedback loop; implemented live in AI Ops. | Unreviewed rows count in denominator, underestimating true error rate. |

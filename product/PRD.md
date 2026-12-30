# Product Requirements Document — ProductSignal AI

- **Author:** Gunjan Jain
- **Version:** 1.0 (Portfolio Baseline)
- **Status:** Implemented MVP (Pre-Pilot)
- **Last Updated:** 2026-12-30

## 1. Vision
Enable small startup product teams to turn scattered, messy customer feedback into evidence-backed product insights, transparent RICE priorities, editable PRDs, and persisted roadmaps — without hallucinated quotes, black-box scoring, or enterprise pricing overhead.

## 2. Problem Statement
Startup PMs, founders, and customer success leads collect feedback across support tickets, surveys, app reviews, user interviews, and CSV spreadsheets. Manually tagging, clustering, summarizing, and justifying roadmap bets consumes hours every week and often degrades into "loudest voice wins." Existing enterprise tools can be expensive or complex for 2–15 person teams, while raw LLM chat prompts lose traceability back to actual customer records.

## 3. Target Users
- **Startup Product Managers** (primary): Triage weekly feedback, maintain PRDs, defend roadmap decisions.
- **Founders** (secondary): Quickly scan top recurring friction without hiring a dedicated research team.
- **Customer Success Leads & Product Analysts** (secondary): Surface high-urgency churn risks and track trends.

## 4. Jobs to Be Done (JTBD)
1. *When* I receive a CSV dump of support tickets or survey notes, *I want* to validate, deduplicate, and classify them quickly *so* I can spot urgent patterns without manual spreadsheet tagging.
2. *When* similar issues repeat across channels, *I want* them grouped into inspectable themes linked to real quotes *so* I can separate isolated anecdotes from recurring problems.
3. *When* prioritizing features, *I want* a transparent RICE calculator with saved rationale *so* stakeholders understand *why* something is scheduled Now vs. Later.
4. *When* moving from insight to execution, *I want* an editable, versioned PRD grounded in real evidence *so* engineering starts with crisp requirements and explicit assumptions.

## 5. Core User Journeys
1. **Register / Sign in → Authorized Workspace** (isolated data per team).
2. **Import CSV / Add Manual Feedback → Validate → Preview → Commit** (formula-safe, deduped).
3. **Run AI Classification → Review/Correct Outputs → Track Human Correction Rate**.
4. **Embed & Cluster Themes → Manually Merge/Split → Inspect Representative Quotes**.
5. **Generate Evidence-Backed Insights → Approve / Edit / Reject** (facts separated from AI suggestions).
6. **Create Feature Proposal → Calculate RICE → Review History & Ranking**.
7. **Generate 14-Section PRD Draft → Edit & Save Versions → Export Markdown → Human Approve**.
8. **Add to Now / Next / Later Roadmap → Reorder via Drag-and-Drop or Accessible Buttons**.
9. **Monitor Product Analytics & AI Operations Metrics** (honest "Unavailable" for unmeasured values).

## 6. Goals & Non-Goals
### Goals
- End-to-end traceable pipeline from raw feedback ID to roadmap card.
- Strict human-in-the-loop approval for insights and PRDs.
- Clear separation between verified observations, AI suggestions, and demo fixtures.
- Reproducible evaluation framework and security/privacy guardrails (workspace isolation, CSRF, prompt-injection containment).

### Non-Goals (MVP)
- Native two-way webhooks/OAuth sync with Zendesk, Intercom, Salesforce, Linear, or Jira (planned v2).
- Real-time collaborative multiplayer editing inside PRDs (CRDTs).
- Billing/subscription monetization engine.
- Automated roadmap approval without human review.

## 7. Functional Requirements
- **FR-1 Auth & Workspaces:** Secure bcrypt password hashing, revocable server-side sessions, CSRF protection, multi-workspace membership & server-side isolation.
- **FR-2 Feedback Import:** UTF-8 CSV upload with size limit, column validation, preview/dry-run, deduplication by normalized hash, spreadsheet formula neutralization, manual entry, search & filters, sample CSV download.
- **FR-3 Classification:** Structured Pydantic output (`category`, `sentiment`, `product_area`, `urgency`, `summary`, verbatim `evidence_excerpt`), prompt-injection framing, bounded retries, manual correction.
- **FR-4 Semantic Clustering:** Workspace-scoped vector embeddings (`pgvector` on PostgreSQL, JSON cosine fallback on SQLite), greedy cosine-centroid clustering, manual merge and split.
- **FR-5 Insights:** Observed facts vs. AI suggestions, `needs_review` flag for low evidence (<3 items), approve/edit/reject workflow.
- **FR-6 Feature Prioritization:** Editable RICE formula `(Reach × Impact × Confidence) / Effort`, zero-effort guard, score history, rationale, AI-estimate labeling.
- **FR-7 PRD Studio:** 14 structured sections, linked evidence sidebar, version history, Markdown export, explicit human approval required.
- **FR-8 Roadmap:** Now/Next/Later board persisted in DB with drag-and-drop and accessible buttons.
- **FR-9 Analytics & AI Ops:** Real DB aggregations with date filters, trace latency avg/p95, success rate, correction rate, eval report integration, optional Langfuse export.

## 8. User Stories & Acceptance Criteria
- *As a PM*, I can upload a CSV with malformed rows and see a row-by-row preview before committing.
- *As a PM*, I can correct an AI classification and immediately see the human correction reflected in AI Ops metrics.
- *As a workspace owner*, I can rest assured a user from another workspace receives `403`/`404` when requesting my workspace data.
- *As a reviewer*, I can inspect verbatim excerpts linked to every theme, insight, and PRD — no fabricated quotes.

## 9. Risks & Mitigations
| Risk | Mitigation |
|---|---|
| Prompt injection embedded in customer feedback | Untrusted-data XML delimiters, strict Pydantic schema, substring check on excerpts, injection test cases |
| Hallucinated quotes or unsupported recommendations | Verbatim excerpt verification + facts vs. AI suggestion split + mandatory human approval |
| Privacy leakage to external LLMs | `allow_external_ai` workspace opt-in gate; local demo/local-model modes |
| Overfitting demo metrics | Explicit "Demo Deterministic Mode" badge in UI, JSON/MD reports, and README |

## 10. Success Metrics
See [metrics.md](metrics.md) for exact definitions, formulas, event sources, and limitations.

## 11. Launch Plan
1. **MVP (Complete):** Local/Docker full stack, synthetic demo workspace, CI, evaluation suite.
2. **Pilot (Planned):** 5–10 real startup PMs/founders following [pilot-plan.md](pilot-plan.md).
3. **Version 2 (Planned):** Live helpdesk connectors, SSO, Slack alerts, automated LLM-judge calibration with human review.

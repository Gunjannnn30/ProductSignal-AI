# Portfolio Case Study — ProductSignal AI

- **Author:** Gunjan Jain (Computer Science Undergraduate, AI & Data Science)
- **Status:** MVP Built & Verified Locally — Real User Pilot Pending

## 1. Problem
Small startup product teams receive customer feedback across support tickets, surveys, app reviews, interviews, and spreadsheets. Turning that raw stream into defensible roadmap decisions is slow, error-prone, and often detached from direct customer evidence.

## 2. Discovery
*(Pending real interviews.)* A structured 10-question interview guide and competitor review (Productboard, Canny, Dovetail, manual spreadsheets) were prepared before scoping. Key design hypotheses were documented explicitly in [personas.md](personas.md) and [competitor-analysis.md](competitor-analysis.md).

## 3. Hypotheses
1. Separating *observed facts* from *AI suggestions* increases PM trust compared with black-box summaries.
2. Linking verbatim, substring-verified feedback excerpts directly into insights and PRDs prevents hallucination anxiety.
3. Pairing a single tunable clustering threshold with manual merge/split beats opaque auto-grouping.

## 4. Solution
Built **ProductSignal AI**, a full-stack B2B SaaS platform connecting every stage:
CSV / Manual Feedback → Validation & Dedup → AI Classification (with prompt-injection defense) → Embeddings & Theme Clustering → Human-Reviewed Insights → Transparent RICE Prioritization → Versioned 14-Section PRDs → Now/Next/Later Roadmap → Analytics & AI Operations.

## 5. Key Engineering Decisions
- FastAPI + SQLAlchemy 2.x + Pydantic v2 + PostgreSQL/`pgvector` (with documented SQLite local fallback).
- Next.js 15 App Router + TypeScript + Tailwind CSS + Recharts.
- Provider abstraction supporting `demo` (deterministic local), `openai` (structured outputs), and `local` (OpenAI-compatible Ollama/vLLM).
- Optional Langfuse tracing + DB-persisted `ai_traces` / `ai_jobs`.
- Security controls: bcrypt hashing, revocable sessions, CSRF double-submit, server-side workspace isolation, CSV formula neutralization, prompt-injection delimiters & adversarial tests.

## 6. Evaluation
A 120-record synthetic dataset (`evaluations/datasets/feedback_eval.jsonl`: 40 dev, 80 held-out, 6 adversarial prompt-injection cases) was evaluated reproducibly via `python -m evaluations.run` and `python -m evaluations.report`. See `evaluations/reports/latest_report.md` for exact measured outputs and explicit limitations. Live LLM benchmark results remain **pending** API key execution.

## 7. Pilot Feedback
**Pending.** Pilot onboarding, consent, and 5-task checklist are ready in [pilot-plan.md](pilot-plan.md).

## 8. Results
- Functional MVP built and tested end-to-end: **Completed**
- Automated backend tests, linting, frontend typecheck/build: **Verified locally** (see delivery report)
- Real pilot adoption metrics (Activation Rate, Time to First Insight, WAW): **Pending pilot**

## 9. Lessons Learned
- Building realistic synthetic edge cases early (e.g., adversarial prompt injections, `.local` email validation, Bearer vs. cookie logout session revocation) caught real security and UX bugs before shipping.
- Explicit honesty about demo vs. live LLM outputs makes AI engineering work far more credible than inflated synthetic claims.

## 10. Next Steps
1. Run the 5–10 user startup pilot and record findings without bias.
2. Benchmark `AI_PROVIDER=openai` and an open-weight local model on the held-out evaluation split.
3. Add Zendesk/Intercom read-only ingestion and two-way Linear issue export based on pilot pull.

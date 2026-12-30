# ProductSignal AI

[![CI](https://github.com/Gunjannnn30/ProductSignal-AI/actions/workflows/ci.yml/badge.svg)](https://github.com/Gunjannnn30/ProductSignal-AI/actions/workflows/ci.yml)

> **AI-powered product intelligence platform that transforms raw customer feedback into structured classifications, semantic themes, evidence-backed insights, transparent RICE feature priorities, editable versioned PRDs, and persisted product roadmaps.**

- **GitHub Repository:** [https://github.com/Gunjannnn30/ProductSignal-AI](https://github.com/Gunjannnn30/ProductSignal-AI)
- **Live Public Deployment:** *Pending Render account authorization / plan approval — Blueprint ready in [`render.yaml`](render.yaml)*
- **Author:** Gunjan Jain (Computer Science Undergraduate, AI & Data Science)

---

## Screenshots (Live Seeded Synthetic Demo)

![ProductSignal AI Overview Dashboard](docs/screenshots/overview-desktop.png)

| Customer Feedback | Semantic Themes |
|---|---|
| ![Feedback](docs/screenshots/feedback-desktop.png) | ![Themes](docs/screenshots/themes-desktop.png) |

| Evidence-Backed Insights | RICE Feature Prioritization |
|---|---|
| ![Insights](docs/screenshots/insights-desktop.png) | ![Prioritization](docs/screenshots/prioritization-desktop.png) |

| AI PRD Studio | Product Roadmap (Now / Next / Later) |
|---|---|
| ![PRDs](docs/screenshots/prds-desktop.png) | ![Roadmap](docs/screenshots/roadmap-desktop.png) |

| Product Analytics | AI Operations & Observability |
|---|---|
| ![Analytics](docs/screenshots/analytics-desktop.png) | ![AI Operations](docs/screenshots/ai-ops-desktop.png) |

| Mobile Overview (`390×844`, zero horizontal overflow) |
|---|
| ![Mobile Overview](docs/screenshots/overview-mobile.png) |

---

## Problem Statement
Small startup product teams receive customer feedback across support tickets, surveys, app reviews, user interviews, and CSV spreadsheets. Manually tagging, clustering, prioritizing, and justifying roadmap decisions wastes hours each week and breaks traceability between raw customer evidence and shipped features.

**ProductSignal AI** answers six core questions:
1. What are customers struggling with?
2. Which feature requests are most common?
3. Which problems are urgent?
4. What exact verbatim evidence supports each recommendation?
5. What should the team prioritize next (with transparent assumptions)?
6. How does an approved insight become an editable, versioned PRD and roadmap item?

---

## Architecture

```mermaid
flowchart LR
    UI["Next.js 15 App Router<br/>Runtime Proxy (/api/v1/[...path])"]
    API["FastAPI REST API<br/>/api/v1/* + OpenAPI"]
    SVC["Domain Services<br/>Auth · Feedback · Pipeline · Product · Analytics"]
    DB[("PostgreSQL + pgvector<br/>(SQLite fallback locally)")]
    AI["AI Provider Interface<br/>demo | openai | local"]
    OBS["AI Ops & Optional Langfuse<br/>ai_jobs · ai_traces"]

    UI -- "First-Party Cookie + CSRF" --> API
    API --> SVC
    SVC --> DB
    SVC --> AI
    SVC --> OBS
    AI -. "Optional OTEL Traces" .-> OBS
```

### AI Workflow Pipeline

```mermaid
flowchart TD
    A["CSV Upload / Manual Entry"] --> B["UTF-8, Size, Column & Formula-Injection Validation"]
    B --> C["SHA-256 Deduplication"]
    C --> D["Structured Classification (Pydantic + Untrusted-Data Delimiters)"]
    D --> E["Verbatim Evidence Excerpt Check"]
    E --> F["Embeddings (Model-Version Isolated, pgvector / Cosine Fallback)"]
    F --> G["Greedy Cosine-Centroid Clustering (Preserves Approved Insights)"]
    G --> H["Evidence-Backed Insights (Facts vs. AI Suggestions)"]
    H --> I{"Human Approval"}
    I --> J["RICE Prioritization + Score History"]
    J --> K["14-Section Versioned PRD Draft + Markdown Export"]
    K --> L{"Human PRD Approval"}
    L --> M["Now / Next / Later Roadmap"]
```

---

## Key Features
- **Auth, Roles & Workspace Isolation:** `bcrypt` hashing, revocable DB-backed sessions (`HttpOnly` cookie + Bearer), double-submit CSRF protection, `owner`/`admin`/`member`/`viewer` RBAC (viewers are strictly read-only), and server-side cross-workspace denial (`403`/`404`).
- **Feedback Import & Safety:** CSV upload with column/size/UTF-8 validation, dry-run preview, SHA-256 deduplication, spreadsheet formula neutralization (`'=`), manual entry, search/filters, pagination, and downloadable synthetic sample CSV.
- **AI Classification:** Strict Pydantic schemas, `<untrusted_feedback>` prompt-injection delimiters, bounded retries, request timeouts, verbatim evidence excerpt verification, and human correction tracking.
- **Semantic Clustering & Evidence Preservation:** Unconstrained `pgvector` `vector` column (`0002_embedding_model_isolation`) with uniqueness on `(feedback_id, model_name)` and provider-namespaced embedding spaces so mixed model dimensions never collide. Reclustering preserves manual themes AND themes linked to approved/rejected insights.
- **RICE Prioritization & 14-Section PRD Studio:** Editable `(Reach × Impact × Confidence) / Effort` calculator with zero-effort validation and history; versioned 14-section PRD generator with linked evidence, Markdown export, and mandatory human approval.
- **Analytics & AI Operations:** Real DB aggregations with date filters, pipeline jobs, avg/p95 latency, human correction rate, evaluation report summary, optional Langfuse tracing, and explicit **Unavailable** display when metrics are unmeasured.
- **Production Safety:** `validate_production_settings()` fails fast on insecure `SECRET_KEY`, `COOKIE_SECURE=false`, SQLite in production, or wildcard/localhost `ALLOWED_ORIGINS`. `AUTO_CREATE_SCHEMA=false` in production ensures migrations run via `alembic upgrade head`.

---

## Quick Start

### Windows PowerShell (Local Development — SQLite Fallback)
```powershell
uv venv .venv --python 3.11
uv pip install --python .venv/Scripts/python.exe -e "./backend[dev]"
.venv\Scripts\python.exe scripts/seed_demo.py
.venv\Scripts\uvicorn.exe app.main:app --app-dir backend --reload --port 8000

# New terminal
cd frontend
npm ci
npm run dev
```

### Linux / macOS (Local Development — SQLite Fallback)
```bash
uv venv .venv --python 3.11
uv pip install --python .venv/bin/python -e "./backend[dev]"
.venv/bin/python scripts/seed_demo.py
.venv/bin/uvicorn app.main:app --app-dir backend --reload --port 8000

# New terminal
cd frontend
npm ci
npm run dev
```

### Docker Compose (PostgreSQL 16 + pgvector)
```bash
cp .env.example .env
docker compose up --build -d
docker compose exec backend alembic upgrade head
docker compose exec backend python /app/scripts/seed_demo.py
```

Open `http://localhost:3000` (API Swagger UI: `http://localhost:8000/docs`).

**Local Synthetic Demo Login:**
- Email: `demo@productsignal.local`
- Password: `DemoPassword123!`
- *(Hidden automatically in production builds when `NEXT_PUBLIC_DEMO_MODE_HINT=false`.)*
- Reset demo workspace only: `python scripts/seed_demo.py --reset`

---

## Deployment Preparation (Render Blueprint)
A production Blueprint is provided in [`render.yaml`](render.yaml) (FastAPI + Next.js with runtime same-origin `/api/v1/[...path]` proxy + PostgreSQL 16). See [`docs/deployment.md`](docs/deployment.md) for setup, `pgvector` enablement, backup, and rollback procedures. **No cloud resources are created automatically.**

---

## Verification & Actual Test Results

| Check | Status | Details |
|---|---|---|
| Backend lint (`ruff check`) | **PASSED** | Zero errors |
| Backend unit & API suite (`pytest`) | **PASSED** | `21 passed` (auth, CSRF, workspace isolation, RBAC viewer, prod config validation, embedding isolation, reclustering evidence preservation, CSV safety, retries, RICE, PRD versioning, roadmap) |
| Alembic fresh migration (`0001 → 0002`) | **PASSED** | Clean upgrade verified on fresh SQLite DB (`exit 0`) |
| Frontend `npm ci`, `typecheck`, `lint` | **PASSED** | Zero TypeScript or ESLint errors |
| Frontend component tests (`Vitest`) | **PASSED** | `5/5 passed` |
| Frontend production build (`next build`) | **PASSED** | `16/16` routes compiled (`ƒ /api/v1/[...path]` dynamic proxy + `/icon.svg`) |
| Playwright E2E (20-check full workflow on `next start`) | **PASSED** | `1 passed (16.1s)` including unauth `401`, CSV preview/import, classification, correction, clustering, insight approval, RICE (`800.00`), PRD `v2` + export MD, roadmap persistence after reload, analytics, AI Ops, logout & redirect |
| Evaluation harness (`demo` deterministic provider) | **PASSED** | Held-out (`n=80`): `98.8%` category accuracy, `98.8%` Macro F1, `100.0%` evidence validity, `0.0%` failure rate *(NOT a live LLM benchmark)* |
| PostgreSQL + `pgvector` integration (`TEST_POSTGRES_URL`) | **SKIPPED** | Local Docker/PostgreSQL not installed; enforced as required non-skipping job in `.github/workflows/ci.yml` |
| Live AI provider test (`OPENAI_API_KEY` / `AI_BASE_URL`) | **SKIPPED** | No live credentials configured in this environment |
| Docker Compose build & startup | **BLOCKED** | `docker` CLI not installed on this Windows machine |
| Public cloud deployment | **NOT RUN** | Prepared in `render.yaml`; awaiting explicit user authorization & connected hosting account |

---

## Evaluation Framework & Methodology
Run reproducibly:
```bash
python -m evaluations.run
python -m evaluations.report
```
Reports: [`evaluations/reports/latest_report.md`](evaluations/reports/latest_report.md) · [`latest_report.json`](evaluations/reports/latest_report.json).

> **Important Disclosure:** Checked-in metrics reflect the deterministic rule-based `demo` provider on synthetic data (`120` records: `40` dev, `80` held-out). Adversarial label-matching checks are regression smoke tests and do **not** establish comprehensive prompt-injection security against arbitrary LLMs.

---

## Product Management & Engineering Documentation
- **Product (`product/`):** [`PRD.md`](product/PRD.md) · [`personas.md`](product/personas.md) · [`competitor-analysis.md`](product/competitor-analysis.md) · [`roadmap.md`](product/roadmap.md) · [`user-research.md`](product/user-research.md) · [`metrics.md`](product/metrics.md) · [`decision-log.md`](product/decision-log.md) · [`case-study.md`](product/case-study.md) · [`pilot-plan.md`](product/pilot-plan.md)
- **Engineering (`docs/`):** [`architecture.md`](docs/architecture.md) · [`api.md`](docs/api.md) · [`security.md`](docs/security.md) · [`deployment.md`](docs/deployment.md) · [`demo-script.md`](docs/demo-script.md)
- **Contributing:** [`CONTRIBUTING.md`](CONTRIBUTING.md)

---

## Known Limitations
1. Local verification used SQLite fallback; real PostgreSQL + `pgvector` execution runs in GitHub Actions CI or any Docker/Postgres environment.
2. Live OpenAI/local-model evaluation and Langfuse trace export require real credentials.
3. No real user pilot or external cloud deployment has been performed yet.
4. Direct helpdesk connectors (Zendesk/Intercom/Slack/Linear) are scoped for Version 2 pending pilot validation.

---

## References & Attribution
Built from scratch using official documentation and patterns from [FastAPI](https://github.com/fastapi/fastapi), [Next.js](https://github.com/vercel/next.js), [pgvector](https://github.com/pgvector/pgvector), [OpenAI Agents SDK](https://github.com/openai/openai-agents-python), [Langfuse](https://github.com/langfuse/langfuse), and [Render Blueprints](https://render.com/docs/blueprint-spec).

# ProductSignal AI — API Reference

Interactive OpenAPI/Swagger documentation is served live by FastAPI at:
- Swagger UI: `http://localhost:8000/docs`
- ReDoc: `http://localhost:8000/redoc`
- OpenAPI JSON: `http://localhost:8000/openapi.json`

## Authentication & Scoping
- Authenticate via `POST /api/v1/auth/login` or `POST /api/v1/auth/register`.
- Browser clients receive an HTTP-only `ps_session` cookie plus a readable `ps_csrf` double-submit cookie (sent back as `X-CSRF-Token` on `POST`/`PUT`/`PATCH`/`DELETE`).
- API clients may alternatively pass `Authorization: Bearer <access_token>`.
- Workspace-scoped endpoints accept `?workspace_id=<id>` or header `X-Workspace-Id: <id>`. If omitted, the user's first authorized workspace is used. Cross-workspace access returns `403` (or `404` for inaccessible entity IDs).

## Core Route Groups
| Method | Route | Purpose |
|---|---|---|
| GET | `/health`, `/ready` | Liveness and DB/pgvector readiness checks |
| POST | `/api/v1/auth/register`, `/login`, `/logout` | Account & session lifecycle |
| GET | `/api/v1/auth/me` | Current user, authorized workspaces, AI/DB status |
| GET/POST/PATCH | `/api/v1/workspaces`, `/{id}` | Workspace management & external AI opt-in |
| GET/POST | `/api/v1/workspaces/{id}/members` | List/add workspace members |
| DELETE | `/api/v1/workspaces/{id}/data?confirm=true` | Full workspace data deletion |
| GET | `/api/v1/feedback/sample-csv` | Download synthetic sample CSV |
| GET/POST | `/api/v1/feedback` | Search/filter/paginate or manually add feedback |
| POST | `/api/v1/feedback/import?dry_run=bool` | Validate, preview, deduplicate & import CSV |
| GET/DELETE | `/api/v1/feedback/{id}` | View or delete single record |
| PATCH | `/api/v1/feedback/{id}/classification` | Human correction (updates AI Ops correction rate) |
| POST | `/api/v1/classifications/run` | Queue or sync-run AI classification job |
| GET | `/api/v1/jobs/{id}` | Inspect AI job status & progress |
| GET | `/api/v1/themes` | List themes with real linked feedback |
| POST | `/api/v1/themes/cluster` | Embed & run greedy cosine clustering |
| POST | `/api/v1/themes/merge`, `/{id}/split` | Manual theme curation |
| GET/POST/PATCH | `/api/v1/insights`, `/generate`, `/{id}` | Evidence-backed insights |
| POST | `/api/v1/insights/{id}/approve`, `/reject` | Human insight review |
| GET/POST/PATCH | `/api/v1/features`, `/{id}` | Feature proposals ranked by RICE |
| POST | `/api/v1/features/{id}/rice` | Score RICE & save history |
| GET/POST/PATCH | `/api/v1/prds`, `/generate`, `/{id}` | 14-section PRD drafts & edits |
| POST | `/api/v1/prds/{id}/approve` | Human approval to finalize PRD |
| GET | `/api/v1/prds/{id}/versions`, `/export` | Version history & Markdown download |
| GET/POST/PATCH/DELETE | `/api/v1/roadmap`, `/{id}` | Now/Next/Later roadmap items |
| GET | `/api/v1/analytics/overview`, `/trends` | Real DB aggregations with date filters |
| GET | `/api/v1/ai/metrics` | Latency, success rate, corrections, eval results |

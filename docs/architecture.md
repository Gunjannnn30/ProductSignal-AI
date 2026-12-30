# ProductSignal AI — Architecture Overview

## System Architecture

```mermaid
flowchart LR
    UI["Next.js 15 App Router<br/>(TypeScript + Tailwind + Recharts)"]
    API["FastAPI REST API<br/>(/api/v1/* + OpenAPI)"]
    SVC["Domain Services<br/>(Auth, Feedback, Pipeline, Product, Analytics)"]
    DB[("PostgreSQL + pgvector<br/>(SQLite fallback locally)")]
    AI["AI Provider Abstraction<br/>(Demo | OpenAI | Local OpenAI-Compatible)"]
    OBS["AI Ops & Optional Langfuse<br/>(ai_traces + ai_jobs)"]

    UI -- "HTTPS JSON + HTTP-only Cookie + CSRF" --> API
    API --> SVC
    SVC --> DB
    SVC --> AI
    SVC --> OBS
    AI -. "Optional OTEL Traces" .-> OBS
```

## AI Intelligence Pipeline

```mermaid
flowchart TD
    A["CSV Upload / Manual Entry"] --> B["UTF-8, Size, Column & Formula-Injection Validation"]
    B --> C["SHA-256 Deduplication"]
    C --> D["AIJob: Structured Classification (Pydantic + Untrusted-Data Delimiters)"]
    D --> E["Verbatim Evidence Excerpt Verification"]
    E --> F["Embedding Generation (pgvector / cosine fallback)"]
    F --> G["Greedy Cosine-Centroid Clustering (Manual Merge/Split)"]
    G --> H["Evidence-Backed Insights (Facts vs. AI Suggestion)"]
    H --> I{"Human PM Review"}
    I -- "Approve / Edit" --> J["RICE Feature Prioritization"]
    J --> K["14-Section Versioned PRD Draft"]
    K --> L{"Human PRD Approval"}
    L --> M["Now / Next / Later Roadmap"]
```

## Key Technical Design Choices

### 1. Database & Vector Storage
- Primary deployment targets **PostgreSQL 16 with `pgvector`** using an unconstrained `vector` column (`EmbeddingVector(None)`) via migration `0002_embedding_model_isolation` so embeddings from different model versions (e.g., 128d `demo` vs. 1536d `text-embedding-3-small`) can coexist without schema failures.
- `feedback_embeddings` enforces uniqueness on `(feedback_id, model_name)` and all similarity queries (`find_similar_feedback_ids`) filter strictly by `workspace_id`, `model_name`, and `dimensions` (using pgvector `<=>` cosine distance on PostgreSQL).
- Local development and unit tests without Docker run cleanly on **SQLite** using JSON storage and workspace/model-scoped cosine similarity in Python.

### 2. Semantic Clustering Algorithm
- **Method:** Deterministic **greedy cosine-centroid clustering** (`greedy_cosine_centroid_v1`).
- Feedback records are sorted by `feedback_date DESC` and compared against existing cluster centroids using cosine similarity.
- A light product-area match boost (`+0.08`, capped at `1.0`) helps keep unrelated areas from conflating when text is short.
- Records meeting `similarity_threshold` (default `0.42`–`0.45`, tunable in UI) join the best-matching cluster and recompute its normalized centroid; otherwise they seed a new cluster.
- **Evidence Preservation:** Reclustering **preserves** manually curated themes (`is_manual=True`) AND any theme linked to an **approved or rejected `Insight`**, keeping `Insight.theme_id`, `ThemeFeedback`, and `InsightEvidence` records intact.
- **Limitations:** Mildly order-dependent; short generic entries may form singletons. Users can always inspect supporting IDs and **manually merge or split** themes.

### 3. AI Provider Abstraction
- `demo`: Deterministic rule-based classifier + 128-dim semantic-concept hash embeddings (`is_demo=True`). Zero paid API keys required.
- `openai`: Official OpenAI Python SDK using structured Pydantic parsing (`beta.chat.completions.parse`) with bounded retries, token accounting, and optional cost calculation. Requires explicit workspace opt-in (`allow_external_ai=True`).
- `local`: Any OpenAI-compatible inference server configured via `AI_BASE_URL` (e.g., Ollama, vLLM, LM Studio).

### 4. Background Jobs
- Uses a database-backed `ai_jobs` table (`queued` → `running` → `completed` | `failed`) with attempt counts and FastAPI `BackgroundTasks` (plus `sync=true` option for tests and small interactive runs). No Redis/Celery microservice overhead for MVP.

### 5. Observability
- Every AI operation writes structured metadata (model, prompt version, latency, token counts when available, status, input/output IDs — no raw customer feedback text logged by default) into `ai_traces`.
- When `LANGFUSE_PUBLIC_KEY` and `LANGFUSE_SECRET_KEY` are configured, traces are also emitted via Langfuse Python SDK v3+.

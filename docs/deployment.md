# Deployment, Migration & Rollback Guide

## 1. Local Development (Without Docker — SQLite Fallback)
### Windows PowerShell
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

### Linux / macOS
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

## 2. Docker Compose (PostgreSQL 16 + pgvector + Same-Origin Proxy)
```bash
cp .env.example .env
# Update SECRET_KEY in .env before running outside local dev
docker compose up --build -d

# Run controlled database migrations and optional synthetic demo seed
docker compose exec backend alembic upgrade head
docker compose exec backend python /app/scripts/seed_demo.py
```
Verify:
- Frontend: `http://localhost:3000`
- Backend health: `http://localhost:8000/health`
- Backend readiness (checks `pgvector` extension): `http://localhost:8000/ready`

## 3. Production Deployment (Render Blueprint)
See [`render.yaml`](../render.yaml) following official Render docs:
- [Blueprint Specification](https://render.com/docs/blueprint-spec)
- [Deploy FastAPI](https://render.com/docs/deploy-fastapi)
- [PostgreSQL Extensions (`pgvector`)](https://render.com/docs/postgresql-extensions)

**No cloud resources are created automatically.** To deploy when ready:
1. Push this repository to GitHub (after review & authorization).
2. In Render Dashboard, create a **New → Blueprint** connected to the GitHub repository.
3. Verify plan tiers match your Render account (`basic-256mb` / `starter` are placeholders — free plans may be unavailable or restricted).
4. Set `ALLOWED_ORIGINS` to your deployed frontend HTTPS origin (e.g., `https://productsignal-web.onrender.com`).
5. After PostgreSQL is provisioned, connect via Render PSQL shell and enable `pgvector` once:
   ```sql
   CREATE EXTENSION IF NOT EXISTS vector;
   ```
6. Trigger deploy: `preDeployCommand: alembic upgrade head` runs schema migrations cleanly while `AUTO_CREATE_SCHEMA=false` prevents app startup from mutating production schemas.
7. `productsignal-web` uses same-origin rewriting (`NEXT_PUBLIC_API_URL=""`, `API_PROXY_TARGET=<api url>`) so `HttpOnly`, `Secure`, `SameSite=Lax` cookies and CSRF headers operate first-party over HTTPS.

## 4. Production Guardrails
When `APP_ENV=production`, `validate_production_settings()` fails fast if:
- `SECRET_KEY` is default/weak (`< 32` chars)
- `COOKIE_SECURE` is `false`
- `DATABASE_URL` points to SQLite
- `ALLOWED_ORIGINS` contains `*`, `localhost`, or `127.0.0.1`

## 5. Backup & Rollback Procedures
- **Pre-release DB backup (PostgreSQL):**
  ```bash
  pg_dump "$DATABASE_URL" --format=custom --file=backup_$(date +%Y%m%d_%H%M%S).dump
  ```
- **Rollback a migration (only after reviewing downgrade SQL):**
  ```bash
  cd backend
  alembic downgrade -1
  ```
- **Restore backup if needed:**
  ```bash
  pg_restore --clean --if-exists --dbname="$DATABASE_URL" backup_YYYYMMDD_HHMMSS.dump
  ```
- **Application rollback:** Redeploy the previous Git commit/container image tag in Render/Docker after restoring database compatibility.

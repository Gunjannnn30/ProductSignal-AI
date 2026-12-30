# Security, Privacy & Data Flows

## Implemented Security Controls
- **Password Storage:** `bcrypt` salted hashing (never plaintext).
- **Session Handling:** Cryptographically random opaque tokens stored SHA-256 hashed in the `sessions` table; revoked immediately on logout (works for both cookie and Bearer token authentication).
- **CSRF Protection:** Double-submit cookie (`ps_csrf`) verified with constant-time `hmac.compare_digest` against `X-CSRF-Token` on all cookie-authenticated mutations.
- **Workspace Authorization, Roles & Isolation:** Every workspace-scoped endpoint verifies `WorkspaceMembership` on the server and filters all relational and vector queries by `workspace_id` (and `model_name`/`dimensions` for embeddings). Read-only `viewer` members are blocked (`403`) on all mutation endpoints via `get_writable_workspace_context`. Tested with cross-workspace denial and RBAC tests.
- **Prompt-Injection Defense:** Untrusted customer feedback is wrapped in `<untrusted_feedback>` delimiters, validated against strict Pydantic output schemas, checked to ensure `evidence_excerpt` is a verbatim substring, and tested against adversarial injection inputs.
- **CSV Upload Hardening:** `.csv` extension check, 5 MB default upload limit (`MAX_UPLOAD_MB`), UTF-8 check, row limit, and spreadsheet formula-injection neutralization (`'=` prefixing for cells beginning with `=`, `+`, `-`, `@`, `\t`, `\r`).
- **SQL Injection Protection:** Parameterized SQLAlchemy ORM queries throughout.
- **Security Headers & CORS:** `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy`, `Permissions-Policy`, and explicit allowlisted CORS origins.
- **Redacted Logging:** Custom logging filter strips Bearer tokens, `sk-*` API keys, session cookies, and password fields; raw feedback bodies are not written to logs.
- **Rate Limiting:** Sliding-window rate limiting on login/register endpoints (in-memory for single instance; replace with Redis for multi-instance production).

## External AI Provider Data Flow & Privacy
- By default (`AI_PROVIDER=demo`), **no customer data leaves your machine**.
- Sending workspace feedback to an external LLM API (`AI_PROVIDER=openai`, or `AI_PROVIDER=local` when `AI_BASE_URL` points to a non-loopback/external host) requires **both**:
  1. Configuring provider credentials / URL in the server environment.
  2. Explicitly enabling **Authorize external AI provider** (`allow_external_ai=true`) in **Workspace Settings**.
- Optional Langfuse tracing sends trace metadata (operation name, model name, token counts, latency, prompt version, workspace/record IDs) without logging raw customer feedback content.

## Data Retention & Deletion
- Workspaces retain imported feedback until deleted.
- Individual feedback items can be deleted from `/feedback`.
- Full workspace product data deletion is available to workspace owners via **Settings → Delete workspace data** (`DELETE /api/v1/workspaces/{id}/data?confirm=true`).

## Known Security Limitations (Pre-Production)
- In-memory rate limiting resets on restart and is per-process.
- No MFA/passkeys or SSO/SAML in MVP.
- Production deployments must set `COOKIE_SECURE=true`, HTTPS termination, and a strong random `SECRET_KEY`.

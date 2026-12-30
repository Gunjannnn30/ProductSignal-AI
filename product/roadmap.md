# ProductSignal AI — Staged Roadmap

## Stage 1: MVP (Implemented in This Repository)
- **Focus:** Prove the complete feedback-to-roadmap workflow locally with strict security, real persistence, and measurable AI evaluation.
- **Key Deliverables:** Auth & workspace isolation, CSV import (preview/dedup/formula safety), structured AI classification with prompt-injection defenses, `pgvector`/cosine clustering + merge/split, evidence-backed insights, transparent RICE calculator, 14-section versioned PRD studio, Now/Next/Later roadmap, real Analytics & AI Ops dashboards, Docker Compose, GitHub Actions CI, reproducible eval harness.

## Stage 2: Pilot (Next — 5 to 10 Startup Users)
- **Focus:** Validate usability, trust in AI outputs, and real-world classification accuracy on messy production feedback.
- **Key Deliverables:**
  - Execute pilot study following [pilot-plan.md](pilot-plan.md).
  - Run held-out evaluations against consented, anonymized real feedback (with `AI_PROVIDER=openai` and/or local open-weight models).
  - Measure real human correction rate and time-to-first-insight.
  - Tune clustering similarity thresholds and cluster naming prompts based on pilot errors.
- **Dependencies:** Pilot user consent agreements, managed PostgreSQL + `pgvector` staging instance, Langfuse workspace for live trace inspection.

## Stage 3: Version 2 (Future)
- **Focus:** Reduce manual ingestion friction and integrate into existing engineering workflows.
- **Candidates (Pending Pilot Validation):**
  1. **Direct Helpdesk Ingestion:** Read-only sync from Zendesk, Intercom, and Slack threads (addresses CS lead persona assumption).
  2. **Two-Way Engineering Sync:** Push approved PRDs/roadmap items to Linear and Jira.
  3. **Scheduled Executive Digests:** Automated weekly Markdown/PDF/Slack summaries for founders.
  4. **Calibrated LLM-as-a-Judge Faithfulness Scoring:** Pair automated checks with human review rubric agreement (`Cohen's kappa`).
  5. **Enterprise Controls:** OIDC/SAML SSO, fine-grained RBAC enforcement on every mutation, Redis-backed distributed rate limiting & Celery/Arq worker queue.

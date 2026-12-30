# Contributing to ProductSignal AI

Thank you for contributing!

## Development Workflow
1. Fork or branch from `main`.
2. Never commit `.env`, API keys, SQLite `.db` files, or private customer feedback.
3. Run all relevant checks locally before opening a pull request:
   - Backend lint: `ruff check backend/app backend/tests evaluations`
   - Backend tests: `pytest backend/tests -v -m "not live_ai"`
   - Frontend: `cd frontend && npm ci && npm run typecheck && npm run lint && npm test && npm run build`
4. Include or update tests for every behavior change, especially around authorization, workspace isolation, migrations, and AI schema validation.
5. Keep AI evaluation disclosures honest: never mix `demo` deterministic scores with live LLM benchmark reports.

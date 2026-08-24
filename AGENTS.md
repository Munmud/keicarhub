# AGENTS.md — keicarhub.com

Kei-car marketplace: React SPA → HTTP API → Lambda (Python) → DynamoDB + S3. Cognito auth, Komoju payments (Phase 2). Backend runtime pivot: Node.js → Python — see `docs/decisions/backend-python.md`.

**Plan of record:** `todo.md` — steps in order, never skip ahead. Mark each step `[x]` with a one-line note when done. Stop after Step 80 until Phase 2 is explicitly approved.

## Layout
- `backend/functions/` — Lambda handlers (Python: one folder per function with `handler.py` + colocated `test_handler.py`; `local-issuer` carries `requirements.txt`)
- `backend/layers/` — shared Lambda layers (db layer = pure-source `python/db/`, boto3 from the runtime; host venv at `backend/.venv` from `requirements-dev.txt`)
- `frontend/` — Vite + React SPA (staff admin = protected route here, no separate app)
- `infra/template.yaml` — SAM template, single source of truth for local AND prod
- `scripts/` — local-dev helpers · `docs/decisions/` — ADRs

## Commands (from repo root)
- `docker compose up -d` — DynamoDB Local :8000 + LocalStack (S3) :4566
- `powershell scripts/create-local-table.ps1` — create the local table + media bucket (matches template)
- `powershell scripts/start-local-api.ps1` — sam build (Docker) + sam local API on :3000 (sets the dummy AWS identity that matches the table script)
- `cd backend && .venv\Scripts\python -m pytest` — pytest suite (needs `docker compose up -d`: db-layer tests + table parity check run against DynamoDB Local on a dedicated `keicarhub-test-main` table)
- `backend\.venv\Scripts\python.exe scripts\generate_openapi.py` — regenerate `docs/openapi.yaml` after any models/route change (then run pytest — spec freshness is enforced)
- `cd frontend && npm test` — Vitest · `npm run dev` — Vite dev server :5173
- `backend\.venv\Scripts\python.exe scripts\verify-local-loop.py` — full local-loop check (Step 12)

## Rules
1. **TDD** — failing test first for every backend module (pytest) and frontend module (Vitest).
2. **$0 AWS spend in Phase 1** — everything runs locally (sam local + emulators). Never deploy until Phase 2 approval.
3. **Auction/sourcing terms are internal-only** (auction site, lot number, bid, won/lost): allowed in internal APIs/DB/admin UI only — never in public APIs or customer-facing UI. Customers see only **In Stock** / **Pre-Order**. Enforced by automated test from Step 74.
4. **Prod parity** — `infra/template.yaml` deploys as-is in Phase 2; the only local/prod differences are documented ADRs in `docs/decisions/`.
5. Current deliberate local/prod difference: local mock JWT issuer — see `docs/decisions/local-auth.md`.
6. **API contracts are generated, not hand-maintained** — every contract-tested endpoint gets a colocated pydantic `models.py` (import-light: pydantic + pure db modules only); `docs/openapi.yaml` is regenerated via `scripts/generate_openapi.py` and enforced by `backend/tests/test_openapi.py` (spec freshness + template↔spec route parity). Spec file only — no swagger page; view at editor.swagger.io (`docs/decisions/api-contracts-pydantic-openapi.md`).

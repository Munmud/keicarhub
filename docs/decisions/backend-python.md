# ADR: Backend runtime is Python (rewrite of Steps 1-20)

- Status: Accepted (2026-08-24)
- Replaces: the Node.js implementation of todo.md Steps 1-20 (deleted in the same commit as this ADR)

## Context

Steps 1-20 were originally built on Node.js (nodejs22.x, AWS SDK v3, Jest). At the end of
Section B roughly 75% of the backend (~60 todo steps) was still unwritten. Continuing in Node
would have meant maintaining two runtimes (Python tooling was already required on the host for
general scripting) or a permanent mixed stack. The team prefers Python for the remaining ~75%.

## Decision

The backend is Python only. Steps 1-20 were rewritten 1:1 before starting Section C:

- **Runtime:** `python3.13` in `infra/template.yaml`. Code is written 3.11-compatible so the
  host interpreter (3.11.9) can run pytest; `sam local` executes in the python3.13 Docker
  image regardless of host version.
- **AWS SDK:** plain `boto3` resource API — no Powertools, no AWS SDK v3. The AWS Lambda
  Python runtime bundles boto3, so `backend/layers/db/python/db/` is pure source with zero
  vendored dependencies. Only `functions/local-issuer` has a dependency (`PyJWT` in its
  `requirements.txt`); that is why `scripts/start-local-api.ps1` now runs `sam build
  --use-container` before `sam local start-api`.
- **Layer layout:** `backend/layers/db/python/db/` (Lambda Python-layer convention). Host
  tests import it via `backend/pytest.ini` (`pythonpath = layers/db/python`).
- **Tests:** pytest replaces Jest (`cd backend && .venv/Scripts/python -m pytest`). The
  db-layer integration tests still run against DynamoDB Local on the dedicated
  `keicarhub-test-main` table, recreated per run by a session fixture in
  `backend/layers/db/tests/conftest.py` (the pytest equivalent of the old Jest
  globalSetup/globalTeardown). The template-parity guard lives on as
  `test_parity_with_template.py` (PyYAML with CloudFormation-tag constructors).
- **Dependencies on host:** `backend/requirements-dev.txt` -> gitignored `backend/.venv`
  (`python -m venv .venv && .venv/Scripts/python -m pip install -r requirements-dev.txt`).

## Invariants preserved (byte-identical public contracts)

- HTTP API routes, JSON shapes, and error semantics are unchanged (same names, same keys,
  Z-suffixed ISO-8601 timestamps via `now_iso()` = milliseconds precision + `Z`).
- `docs/data-model.md` is untouched: same physical schema, same key patterns, same
  `internal_*` visibility rules, same order-status machine and public labels.
- `docs/decisions/local-auth.md` stays valid: the mock issuer still emits Cognito
  ID-token-shaped HS256 JWTs (token_use/email/cognito:username/cognito:groups/sub/iss/aud/iat/exp).

## Internal (non-contractual) changes

Python-idiomatic naming inside the codebase only: snake_case module/function names
(`create_listing`, `list_listings`), DAL functions take a boto3 `Table` resource instead of
(docClient, tableName), and typed exceptions (`ValidationError`, `NotFoundError`,
`ConflictError` in `db/errors.py`) replace `err.name` tags. `transact_write_items` goes through `table.meta.client` (resource Tables have no
transact helper): modern botocore (>= ~1.40) auto-marshals plain Python values in
client-level DynamoDB calls ("AttributeValue document type"), so the layer passes
PLAIN dicts — pre-serializing with `TypeSerializer` now gets values double-wrapped
as `M`-maps and rejected with `Invalid attribute value type`. Numbers read back
from DynamoDB arrive as `Decimal`; handlers that return items to HTTP must convert
(`json.dumps(..., default=str)` or int-cast) — first needed in Section C.

## Consequences

- Steps 1-20 notes in `todo.md` describe the original Node implementation; the boxes stay
  `[x]` because this rewrite is verified by the same gates (pytest suite green, idempotent
  table script, `sam build`, verify-local-loop 4/4).
- First `sam build --use-container` pulls the Python 3.13 build image (one-time Docker cost).
- The Node nested-`node_modules` layer trap (and its .gitignore exception block) is gone.

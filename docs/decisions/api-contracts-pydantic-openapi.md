# ADR 002 — API contracts: pydantic models at the edge + generated, test-enforced OpenAPI spec

**Date:** 2026-08-24 · **Status:** Accepted (client-directed addition after todo.md Step 31)

## Context

Eight tested routes exist (`hello`, `health`, `local-auth/token`, `auth/signup`, `auth/login`, `auth/me`,
`listings`, `listings/{id}`) with validation logic hand-rolled per handler (catalog membership, listing-type
whitelist, limit parsing, Decimal-safe JSON). The SPA team needs a machine-readable contract to code against,
and the client wants confidence that documented behavior matches shipped behavior — without hosting anything.

## Decision

1. **pydantic v2 at the function edge, nowhere else.** Each contract-tested function gets a colocated
   `models.py` (`SignupRequest`, `LoginRequest`/`LoginResponse`/`CustomerPublic`, `ListingsQuery`/
   `ListingPublic`/`ListingsResponse`). Handlers parse via `model_validate` and respond via
   `model_dump(mode="json")` (Decimal → JSON number, replacing hand-rolled encoder paths where the field is
   declared). Layers (`db`, `auth`) stay **pure-source** — they already own business validation and must keep
   importing without pydantic/boto3 pinning.
2. **Function-level deps only.** pydantic ships in each function's `requirements.txt` (SAM never installs
   layer deps — same hard-learned rule as PyJWT, see `docs/decisions/local-auth.md` update).
3. **Import-light models.** `models.py` imports only pydantic + pure db modules (`db.catalog`,
   `db.listings` constants) — no boto3, no env reads — so handler tests and the spec generator load them
   anywhere. Handlers load their sibling `models.py` via `importlib` under a **unique module name**
   (`keicarhub_<fn>_models`) because pytest's importlib mode doesn't put the function dir on `sys.path`, and a
   bare `import models` would collide across functions.
4. **Behavior-preserving retrofit.** pydantic `ValidationError` → 400 `{"error": "field: msg; …"}`; tested
   error tokens (`listing_type`, `catalog`, `limit`, exact 401/404 strings) survive — all 142 pre-existing
   tests stayed green **unedited**. `CustomerPublic` is deliberately duplicated per function (signup/login/me):
   functions are self-contained deployment units.
5. **`docs/openapi.yaml` is generated, never hand-edited.** `scripts/generate_openapi.py` derives it from the
   same models the handlers validate with (`model_json_schema(ref_template=…)`, nested `$defs` lifted to
   `#/components/schemas/*`), OpenAPI 3.1, `/local-auth/token` tagged `local-only`. **Spec file only — no
   swagger UI page in the app** (client decision); view it at https://editor.swagger.io (File → Import file).
6. **The spec is enforced by tests** (`backend/tests/test_openapi.py`): regeneration-in-memory must equal the
   committed file byte-for-byte (freshness), every template `HttpApi` event appears in the spec and vice versa
   (route parity), and every `$ref` resolves. A new tested endpoint therefore requires models.py + regen + spec
   routes or the suite fails.

## Consequences

- New-endpoint convention (AGENTS.md rule 6): colocated `models.py` → regen spec → suite green.
- Adding a public field means declaring it in `ListingPublic`/`CustomerPublic` (extra fields still pass
  through via `extra="allow"` — the db layer's `to_public` shape stays the source of truth; declared fields
  document and Decimal-proof it).
- YAML quirks handled: the parity test parses `infra/template.yaml` with a tag-tolerant loader (CloudFormation
  `!Ref`/`!Sub`/…), and the generator deep-copies shared schemas so the file has no anchors/aliases.

## Reconciliation (Phase 2)

None needed: schemas already describe the Cognito-mode request shapes (e.g. `password` on login/signup). The
prod server URL placeholder is the only manual edit pending deployment outputs.

# ADR 001 — Local auth: mock JWT issuer with Cognito-shaped tokens

**Date:** 2026-08-23 · **Status:** Accepted (todo.md Step 6)

## Context

Phase 1 runs 100% locally with $0 AWS spend. Cognito Local / emulation options are immature and would add
fragility, but the rest of the app (authorizer, protected routes, admin gating) must be built now and treat
tokens identically to production.

## Decision

Build a minimal **local JWT-issuing Lambda** (`backend/functions/local-issuer`, route `POST /local-auth/token`)
that issues tokens mimicking a **Cognito ID token's claim shape**:

| Claim | Value |
|---|---|
| `sub` | random UUID |
| `iss` | `https://cognito-idp.ap-northeast-1.amazonaws.com/local-mock-pool` (env `TOKEN_ISSUER`) |
| `aud` | `local-client` (env `TOKEN_AUDIENCE`) |
| `token_use` | `"id"` |
| `email`, `cognito:username` | from request body |
| `cognito:groups` | from request body, defaults to `["customers"]` |
| `iat`, `exp` | now / now + 1h |

## Deliberate local/production differences (the ONLY ones)

1. **Signing**: HS256 with a shared local secret (`LOCAL_JWT_SECRET`) instead of Cognito's RS256/JWKS. Only the
   *verifier* cares; application code reads claim names, which are identical.
2. **No credential verification**: the local issuer accepts any email without a password — acceptable because it
   only exists on a developer machine.
3. No refresh tokens / standard Cognito auth flows.

## Enforcement

`LocalIssuerFunction` carries `Condition: IsLocal` in `infra/template.yaml` — **it is physically not deployed in
`Stage=prod`**, so the mock issuer can never leak to production.

## Reconciliation (Phase 2)

`infra/template.yaml` already declares the real `AWS::Cognito::UserPool`. On deployment, the token authorizer
(Section C) switches verification from the local secret to Cognito's JWKS endpoint; application code — which only
reads claim names like `sub`, `email`, `cognito:groups` — changes nothing.

## Update 2026-08-24 — Section C (todo.md Steps 21-26) landed

The ADR above still governs the LOCAL token shape; Section C built the real auth stack around it:

- **Endpoints**: `POST /auth/signup` (creates the customer + generated `cognito_sub`; password ignored locally),
  `POST /auth/login` (local mode: look up by email → `auth.tokens.issue_token` with the row's stable sub,
  `groups=["customers"]`, 1h TTL; unknown email → generic 401), `GET /auth/me` (first protected route).
- **Shared layer** `backend/layers/auth` (`auth.tokens`): issue/verify/claims-from-event/require-staff. Pure-source
  like the db layer — **PyJWT ships via each function's `requirements.txt`** because SAM installs *function* deps
  only, never layer deps (verified the hard way: a layer `requirements.txt` is silently ignored by `sam build`,
  locally AND for prod packaging).
- **AUTH_MODE env var** (template param `AuthMode`, plain `!Ref`): `local` = HS256 shared secret (this ADR);
  `cognito` = real pool `sign_up`/`initiate_auth` + RS256/JWKS verification (`PyJWT[crypto]` bump needed then).
  This one parameter is the entire Phase 2 switch — same claim names either way.
- **Lambda authorizer** `JwtAuth` (HttpApi, payload 2.0 + simple responses; context values must be scalars →
  `groups` is comma-joined). **sam local does not invoke Lambda authorizers** ("Unable to parse the Lambda ARN",
  aws/aws-sam-cli#7613) — so `claims_from_event()` prefers `requestContext.authorizer.lambda` (prod) and falls
  back to verifying the raw `Authorization` header in the handler. Same checks either way: local auth is enforced
  by the handler, prod by the gateway + handler. Denial e2e accepts 401 or 403 (#9087).
- **Staff gating** (Step 25): the authorizer denies `/admin` and `/admin/*` unless `staff` ∈ `cognito:groups`;
  the first admin routes land in Section D, so the gate is unit-tested now and e2e-tested from Step 31.
- **Customer linkage**: `gsi2` (`SUB#<cognito_sub>` → customer, sparse) lets `/auth/me` resolve sub → customer
  without an email round-trip; `customers.update_customer` relinks the sub when Cognito login reveals the real one.
- **E2E**: `scripts/verify-auth-flow.py` — signup → duplicate 400 → login → `/auth/me` accept → no/garbage/
  HMAC-crafted-EXPIRED denials → local-issuer staff token accepted. 8/8 PASS on sam local.

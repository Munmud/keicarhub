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

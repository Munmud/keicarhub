# keicarhub.com — Serverless Development Plan (AWS Lambda backend, local demo first)

**How to use this file:** Steps are numbered sequentially and must be completed in order — do not skip ahead. Each step has:
`[ ]` = not started · `[/]` = in progress · `[x]` = complete

Mark each step's status and add a one-line note. Steps are atomic — small enough to finish and verify in one sitting. Steps marked **[HUMAN REVIEW]** are genuinely visual/manual checks a script can't fully verify on its own.

**Architecture:** React SPA (S3 + CloudFront) → API Gateway (HTTP API) → Lambda (Python — ported from Node.js 2026-08-24, see `docs/decisions/backend-python.md`) → DynamoDB + S3. Cognito for customer auth. Komoju for Japan payments. See the approved architecture diagram for the full picture.

**Cost rule: zero AWS spend during Phase 1.** All development and the entire demo run locally: AWS SAM CLI (`sam local start-api`) runs the real Lambda code in Docker, DynamoDB Local and LocalStack emulate the data layer, and Komoju's free sandbox mode handles payments. Nothing is deployed to a real AWS account until Phase 2 is approved. Because Phase 2 deploys the *exact same* SAM template rather than rebuilding anything, there's no migration step later.

**Stop after Step 80 (end of Phase 1 Demo)** and wait for explicit approval before starting Step 81 (the first step that touches a real AWS account).

**Auction visibility rule: the auction/sourcing process is internal-only and must never reach customers.** Staff source cars via auction portals (e.g. i-Auc) behind the scenes. Customers only ever see two listing tags — **In Stock** and **Pre-Order** — and neutral order-status labels. Internal APIs, database fields, and admin UI may use real auction terms (auction site, lot number, bid amount, bid deadline, won/lost); public APIs and customer-facing UI never do. Because this is a fully custom backend, this rule is enforced with an actual automated test (Step 74), not just a naming convention.

---

## PHASE 1: DEMO (100% local, $0 AWS spend)

## SECTION A: Project Scaffolding and Local Tooling

### Step 1 — Install core tooling
`[x]` Install Node.js (LTS), AWS CLI, AWS SAM CLI, and Docker Desktop (or Docker Engine) on the development machine.
**Notes:** Node v22.x, AWS CLI 2.x, SAM CLI, Docker Desktop confirmed working on Windows (containers up 19h+).

### Step 2 — Initialize the repository structure
`[x]` Create a git repo with `backend/` (Lambda functions + shared layers), `frontend/` (React app), `admin/` (staff panel, or a protected route inside `frontend/`), and `infra/` (SAM template) folders.
**Notes:** backend/functions/*, frontend/, infra/ + scripts/, docs/decisions/ (ADR-001), AGENTS.md, README.md.

### Step 3 — Initialize the SAM application
`[x]` Run `sam init` with a Node.js Lambda template as the starting point for `infra/template.yaml`.
**Notes:** Node 22 hello-world template used as reference; hand-rolled template.yaml is the source of truth.

### Step 4 — Start DynamoDB Local
`[x]` Run the `amazon/dynamodb-local` Docker image locally; confirm it accepts connections on its default port.
**Notes:** docker-compose service `dynamodb-local` (:8000, `-inMemory -sharedDb`); table `keicarhub-local-main` ACTIVE.

### Step 5 — Start LocalStack for S3 emulation
`[x]` Run LocalStack (free tier) via Docker to emulate S3 for local photo/condition-report storage.
**Notes:** Pinned `localstack/localstack:3.8.1` (newer `latest` requires a PRO license); bucket create/put/list verified, region ap-northeast-1.

### Step 6 — Decide the local auth approach
`[x]` Cognito emulators are immature, so build a minimal local JWT-issuing auth Lambda that mimics Cognito's token shape closely enough for the rest of the app to treat identically; document this as the one deliberate local/production difference, reconciled in Phase 2 when real Cognito is deployed.
**Notes:** ADR-001 in docs/decisions/local-auth.md; `local-issuer` Lambda issues Cognito-shaped JWTs (verified by verify script).

### Step 7 — Draft the SAM template's resource skeleton
`[x]` In `template.yaml`, define placeholders for the future Lambda functions, HTTP API routes, DynamoDB table, S3 bucket, and Cognito User Pool — this is the single source of truth for both local and deployed environments.
**Notes:** HttpApi (CORS for :5173), MainTable, MediaBucket, Cognito placeholder, 3 functions; `Stage` param + `IsLocal` condition for local-only resources.

### Step 8 — Configure environment-based endpoints
`[x]` Add environment variables so Lambda code points at local DynamoDB/S3 endpoints when running via `sam local`, and at real AWS endpoints once deployed — same code, different config.
**Notes:** `DYNAMO_ENDPOINT` param (default DynamoDB Local, '' in prod) — plain `!Ref` params resolve in sam local; `Fn::If` in env vars silently doesn't. Handlers treat empty string as "no override".

### Step 9 — Set up the Lambda test framework
`[x]` Install and configure Jest (or similar) for unit-testing Lambda handlers.
**Notes:** Jest at backend/ root covers all functions (13 tests); Vitest for the frontend (5 tests).

### Step 10 — Scaffold the frontend
`[x]` Initialize a Vite + React app in `frontend/`.
**Notes:** Vite 7 + React 19 SPA; dev server :5173 serves index.html (verified in the Step 12 loop).

### Step 11 — Point the frontend at the local API
`[x]` Configure the frontend's API base URL to `sam local start-api`'s local port during development.
**Notes:** `frontend/.env.development` → `VITE_API_BASE=http://localhost:3000`; `src/lib/api.js` (Vitest-covered) reads it.

### Step 12 — Verify the local loop end-to-end
`[x]` Deploy a trivial "hello world" Lambda + route, call it from the frontend dev server, and confirm the full local chain (frontend → SAM local → DynamoDB Local) works before building real features.
**Notes:** `node scripts/verify-local-loop.mjs` → 4/4 PASS (hello+CORS, health→DDB Local, local-issuer JWT, SPA serving). Section A complete.

---

## SECTION B: Data Model (DynamoDB Single-Table Design)

### Step 13 — Design the single-table schema
`[x]` Define partition/sort key patterns for Listings, Orders, Customers, and internal sourcing data, plus any Global Secondary Indexes needed (e.g. list orders by customer, list orders needing staff action).
**Notes:** Canonical doc at `docs/data-model.md` — one table `keicarhub-${Stage}-main`, lowercase `pk/sk/gsi1pk…gsi3sk`, 3 shared GSIs, `internal_*` prefix + one generic public serializer.

### Step 14 — Add the table definition to the SAM template
`[x]` Define the DynamoDB table and its GSIs as a resource in `template.yaml`.
**Notes:** MainTable now carries 8 attribute defs + gsi1/gsi2/gsi3 (ALL projection, PAY_PER_REQUEST); added `DbDataLayer` layer resource. Held in sync with `db/schema.js` by the parity test.

### Step 15 — Create the equivalent table in DynamoDB Local
`[x]` Script table creation against DynamoDB Local matching the same schema, so local dev and eventual deployment stay in sync.
**Notes:** `scripts/create-local-table.mjs` builds the table from `db/schema.js` (idempotent; recreates on drift — verified: old skeleton detected → recreated with gsi1-3 ACTIVE); ps1 is now a thin wrapper keeping the dummy-identity pinning.

### Step 16 — Build the Listings data-access layer
`[x]` Write a shared Lambda layer module with CRUD helpers for listings.
**Notes:** `db/listings.js` (mounted via `DbDataLayer`): create/get/update/archive + `listListings` (gsi1, ACTIVE, newest first) + `listListingsByModel` (gsi2); public reads always pass `toPublic()`.

### Step 17 — Build the Orders data-access layer
`[x]` Write CRUD + status-transition helpers for orders.
**Notes:** `db/orders.js`: create (+ first STATUSEVENT in one TransactWriteItems), `listOrdersByCustomer` (gsi2), `listOrdersByStatus` staff queue (gsi3), `transitionStatus` (conditional transaction; ALLOWED_TRANSITIONS map + ORDER_STATUS_LABELS derived label — single source of truth for Steps 38/71).

### Step 18 — Build the Customers data-access layer
`[x]` Write CRUD helpers for customer records.
**Notes:** `db/customers.js`: create/get/update + `getCustomerByEmail` (gsi1); emails lowercased end-to-end; duplicate-email guard.

### Step 19 — Build internal sourcing-field helpers (staff-only)
`[x]` Write helpers for auction site, lot number, bid deadline, target bid amount, and sourcing notes — kept in a clearly separated module so it's easy to confirm these never leak into public-facing code paths.
**Notes:** `db/sourcing.js` is the ONLY writer of `internal_*` listing fields (incl. `internal_target_bid_yen`, `internal_negotiation_deadline`); `updateSourcingStatus` moves listings between gsi3 staff queues; `listListingsBySourcingStatus` returns staff-only full items.

### Step 20 — Unit test the data-access layer
`[x]` Write Jest tests for all data-access helpers against DynamoDB Local.
**Notes:** 47 new tests (60 total, all green) run against a dedicated `keicarhub-test-main` table recreated per run by globalSetup (Docker required); includes the template↔schema parity test (`js-yaml` v4, dev-dep only). *(2026-08-24 port: rewritten 1:1 in pytest — same 60 tests, all green; see `docs/decisions/backend-python.md`.)*

---

## SECTION C: Authentication

### Step 21 — Define the Cognito User Pool in the template
`[x]` Add a Cognito User Pool resource (with a staff group) to `template.yaml` for eventual deployment; local dev continues using the Step 6 mock issuer in the meantime.
**Notes:** UserPool + public SPA UserPoolClient (`ALLOW_USER_PASSWORD_AUTH`/`ALLOW_REFRESH_TOKEN_AUTH`, `GenerateSecret: false`, `PreventUserExistenceErrors`) + `staff` UserPoolGroup + `AuthMode`/`SiteUrl` params + pool/client Outputs. Guarded by `layers/auth/tests/test_template_auth.py`; `sam validate` clean.

### Step 22 — Implement the signup Lambda
`[x]` Build the customer signup endpoint (mocked locally per Step 6).
**Notes:** `POST /auth/signup` — local mode creates the customer with a generated `cognito_sub` (password ignored, ADR-001); `AUTH_MODE=cognito` proxies the pool `sign_up` first (Stubber-tested). Duplicate email → 400. First `Layers: [!Ref DbDataLayer]` consumer.

### Step 23 — Implement the login Lambda
`[x]` Build the customer login endpoint, issuing a signed token.
**Notes:** `POST /auth/login` — local mode mints an HS256 ID-token-shaped JWT via `auth.tokens.issue_token` (sub = the row's `cognito_sub`, `groups=["customers"]`, 1h TTL); unknown email → generic 401. Cognito mode = `USER_PASSWORD_AUTH` + lazy sub relink via `customers.update_customer` (Stubber-tested).

### Step 24 — Implement the JWT verification authorizer
`[x]` Build a Lambda authorizer (or middleware) that verifies tokens on protected routes.
**Notes:** New shared layer `layers/auth` (`tokens.py`: issue/verify/claims_from_event/require_staff; PyJWT via per-function `requirements.txt` — SAM installs function deps only, NEVER layer deps). HttpApi Lambda authorizer `JwtAuth` (payload 2.0 + simple responses, scalar context with comma-joined groups) protects `GET /auth/me`. sam local SKIPS the authorizer ("Unable to parse the Lambda ARN", #7613) → `claims_from_event` falls back to verifying the `Authorization` header in the handler — same checks, defense in depth.

### Step 25 — Implement staff/admin role checking
`[x]` Extend the authorizer to check a staff-group claim, gating all `/admin/*` routes.
**Notes:** `require_staff`/`groups_of` in `auth.tokens`; the authorizer denies `isAuthorized: false` for `/admin` and `/admin/*` unless `staff` ∈ `cognito:groups` (unit-tested; e2e lands with the first admin route in Step 31+ — sam local doesn't invoke authorizers, see Step 24 note).

### Step 26 — Test the full auth flow locally
`[x]` Script signup → login → call a protected route, confirming the token is accepted and rejected correctly when missing/invalid.
**Notes:** `scripts/verify-auth-flow.py` (stdlib urllib+hmac): signup 201 → duplicate 400 → login (stable sub, groups, 1h TTL) → `/auth/me` 200 with token → 401 with no/garbage/HMAC-crafted-EXPIRED token → local-issuer staff token accepted. 8/8 PASS against sam local; `verify-local-loop.py` still 4/4.

---

## SECTION D: Public Listings API

### Step 27 — Implement `GET /listings`
`[x]` List/filter listings by Model and Listing Type (**In Stock** / **Pre-Order** only) — never include internal sourcing fields in the response shape.
**Notes:** `public-listings` function: `?type=`, `?model=`, `?limit=`; unfiltered = both types merged newest-first; ARCHIVED never returned; 400 for bad type/model (catalog)/limit.

### Step 28 — Implement `GET /listings/{id}`
`[x]` Return full public listing detail (photos, condition report, condition grade, price) with the same exclusion of internal fields.
**Notes:** Full `to_public` shape incl. derived `vehicle_class`; unknown AND archived ids both 404 (archived listings simply don't exist publicly).

### Step 29 — Implement image URL resolution
`[x]` Resolve stored S3/LocalStack object keys into usable image URLs in the API response.
**Notes:** SigV4 presigned GET URLs (1 h expiry) generated API-side — offline presigning, no S3 call per request. New `S3Endpoint` template param + `keicarhub-${Stage}-media` bucket name; `create-local-table` script now also creates the LocalStack bucket. Verified live: URL fetched the seeded object from LocalStack.

### Step 30 — Unit test the public listings API
`[x]` Test list and detail endpoints against seeded DynamoDB Local data.
**Notes:** 15 handler tests (test_handler.py) against the disposable keicarhub-test-func-main table — filters, merge ordering, limit, 400/404s, URL resolution (incl. prod-mode https fallback).

### Step 31 — Add an automated "no auction leakage" contract test
`[x]` Write a test asserting that no public API response ever contains an auction site name, lot number, bid amount, bid deadline, or the literal word "auction" — a real automated safeguard for the hidden-auction rule, not just a naming convention.
**Notes:** `test_no_auction_leakage.py`: seeds a listing with juicy internals (AUCNET site, lot 78711, target bid, deadline, notes containing "auction"), then checks raw-body terms + parsed values + storage keys on BOTH endpoints, plus a source guard that the handler never imports db.sourcing.

### Addendum 2026-08-24 (client-approved, outside the step track) — pydantic edge validation + generated OpenAPI spec
`[x]` Retrofit all tested endpoints with colocated pydantic `models.py`; generate `docs/openapi.yaml` from those same models (spec file only — no swagger page; view at editor.swagger.io).
**Notes:** Behavior-preserving — all 142 pre-existing tests stayed green unedited (pydantic `ValidationError` → 400 `field: msg`; tested tokens `listing_type`/`catalog`/`limit` + exact 401/404 strings preserved; `model_dump(mode="json")` handles Decimals). `scripts/generate_openapi.py` regenerates the spec (OpenAPI 3.1, 8 routes, `$defs` lifted to components, `/local-auth/token` tagged local-only); `backend/tests/test_openapi.py` (6 tests) enforces freshness, template↔spec route parity, `$ref` resolution, `?type=`→`listing_type` alias and Decimal-as-number. Deps: pydantic in each function's `requirements.txt` (+ dev), layers stay pure-source. ADR: `docs/decisions/api-contracts-pydantic-openapi.md`.

---


## SECTION E: Admin/Staff Listings API (Internal, Hidden)

### Step 32 — Implement `POST /admin/listings`
`[x]` Create a listing including internal sourcing fields (auction site, lot number, bid deadline, target bid amount, sourcing notes).
**Notes:** Shipped in `backend/functions/admin-listings` (one function, four routes — same shape as public-listings). Colocated import-light `models.py` (`AdminListingCreate`/`AdminListingUpdate`/`AdminListing`/`MediaUploadRequest`/`MediaUploadResponse`); extra="allow" rides public fields through to the db layer (single source of validation truth), while an `internal_*` key NOT in `SOURCING_FIELDS` is a 400 (typo guard). Response = staff view: full item minus storage keys, internals INCLUDED (internal API). `internal_sourcing_status` defaults `SOURCING_IN_PROGRESS` via `_build_item`.

### Step 33 — Implement `PUT /admin/listings/{id}`
`[x]` Update an existing listing, public or internal fields.
**Notes:** Handler splits the patch by prefix — public → `db.listings.update_listing`, `internal_*` → `db.sourcing.update_sourcing` (each layer refuses the other half, so ownership is enforced in the db layer, not the handler). `internal_sourcing_status` is rejected here (400) — it moves only via dedicated transitions. 404 via `NotFoundError`; response is the merged fresh staff read.

### Step 34 — Implement archive/delete for listings
`[x]` Add a soft-delete or archive endpoint for listings no longer offered.
**Notes:** `DELETE /admin/listings/{id}` → `archive_listing` (status=ARCHIVED). Row survives for audit/history (`get_listing(include_internal=True)` still returns it); public detail 404s and lists filter it out. Response 200 with the archived staff view.

### Step 35 — Implement the staff photo/condition-report upload endpoint
`[x]` Accept image uploads to S3/LocalStack for car photos and the condition report scan.
**Notes:** `POST /admin/listings/{id}/media` `{kind: photo|condition_report, filename, content_type}` → `{key, upload_url}`. Presigned PUT (SigV4, 15 min) — no binary through the 6MB Lambda payload; symmetric to Step 29's presigned GET. Key format `<listing_id>/photo-<ts>-<sanitized-name>` / `<listing_id>/condition-report-<ts><ext>`; extension derived from a validated content-type allowlist (jpeg/png/webp/pdf), never from the filename. Key is attached at issuance (photos[] append / condition_report_image set); an abandoned upload only leaves a dead key (presigned GETs 404). Template: function policy `s3:PutObject` on MediaBucket (presigned PUTs authorize against the signer's perms); test round-trips a real PUT through LocalStack.

### Step 36 — Enforce staff-only access on all admin routes
`[x]` Confirm every `/admin/*` route requires the staff-role check from Step 25.
**Notes:** Two layers: gateway `Auth: Authorizer: JwtAuth` on all four events (the authorizer requires the staff group for /admin/*) AND handler-level `require_staff` — sam local does not invoke Lambda authorizers, so the handler is the local gate (same as /auth/me). Enforced by `functions/admin-listings/test_template_guard.py`: every `/admin*` HttpApi event must carry JwtAuth + the PutObject policy must target MediaBucket; 401/403 paths covered in test_handler.py.

### Step 37 — Unit test the admin listings API
`[x]` Test create/update/archive/upload against DynamoDB Local + LocalStack.
**Notes:** `test_handler.py` (20 tests): 401/403 per method, create with internals + derived vehicle_class + default sourcing status, catalog/type/required/unknown-internal_* 400s, malformed JSON, update split (public+internal in one PATCH, untouched fields survive), 404s, sourcing-status patch rejection, archive soft-delete + public view stays internal-free, media presign (real PUT round-trip vs LocalStack on disposable `keicarhub-test-func-media`, mirroring `func_table`), condition-report attach, filename/content-type validation. Spec: `admin` tag + 4 routes + 5 schemas via `generate_openapi.py` (regen'd; freshness/parity green). CORS AllowMethods += PUT/DELETE. Suite: 170 passed (was 148).

---

## SECTION F: Orders and the Deposit/Balance Workflow

### Step 38 — Design the order state machine
`[ ]` Finalize internal states: Deposit Paid → Sourcing In Progress → Won → Balance Due → Balance Paid → Preparing Delivery → Delivered, plus Lost → Refunded. Define the customer-facing neutral label for each:
  - Deposit Paid → **Deposit Received**
  - Sourcing In Progress → **Sourcing In Progress**
  - Won → **Car Secured**
  - Balance Due → **Balance Payment Due**
  - Balance Paid → **Balance Paid**
  - Preparing Delivery → **Preparing Delivery**
  - Delivered → **Delivered**
  - Lost → **Car Unavailable**
  - Refunded → **Refunded**
**Notes:**

### Step 39 — Implement `POST /orders`
`[ ]` Create an order: In Stock listings go straight to a full-payment order; Pre-Order listings create a deposit-only order.
**Notes:**

### Step 40 — Implement `GET /orders/{id}`
`[ ]` Return the customer-facing order view using only the neutral status labels from Step 38.
**Notes:**

### Step 41 — Implement `PUT /admin/orders/{id}/status`
`[ ]` Staff-only endpoint to transition an order's internal status (using real internal terms).
**Notes:**

### Step 42 — Validate state transitions
`[ ]` Reject invalid transitions (e.g. Delivered back to Deposit Paid) at the data-access layer, not just in the UI.
**Notes:**

### Step 43 — Implement inventory locking for In Stock listings
`[ ]` Use a DynamoDB conditional write to atomically prevent an In Stock car from being sold twice — a clean, race-condition-safe check native to the database rather than a bolt-on flag.
**Notes:**

### Step 44 — Unit test the order state machine exhaustively
`[ ]` Test every valid transition and confirm every invalid transition is rejected.
**Notes:**

---

## SECTION G: Payments (Komoju, Sandbox)

### Step 45 — Create a Komoju sandbox account
`[ ]` Sign up for Komoju and obtain sandbox API credentials (manual, third-party signup — not automatable).
**Notes:**

### Step 46 — Implement `POST /checkout`
`[ ]` Create a Komoju payment session for either the deposit amount (Pre-Order) or full price (In Stock).
**Notes:**

### Step 47 — Implement the Komoju webhook receiver
`[ ]` Build a Lambda that verifies Komoju's webhook signature and updates the order's payment status accordingly.
**Notes:**

### Step 48 — Implement the refund-trigger Lambda
`[ ]` When staff mark an order "Lost," call Komoju's refund API automatically.
**Notes:**

### Step 49 — Test the full sandbox payment flow
`[ ]` Script: create order → pay via Komoju sandbox → webhook fires → order status updates correctly.
**Notes:**

### Step 50 — Test the refund flow end-to-end
`[ ]` Script: mark an order "Lost" → refund triggers → webhook confirms → status becomes "Refunded."
**Notes:**

---

## SECTION H: Notifications

### Step 51 — Set up a local email-sending stub
`[ ]` For local development, log outgoing emails to the console instead of sending real mail; wire the same interface to real SES in Phase 2.
**Notes:**

### Step 52 — Write email templates for each customer-visible status
`[ ]` Draft content for Deposit Received, Sourcing In Progress, Car Secured, Balance Payment Due, Balance Paid, Preparing Delivery, Delivered, Car Unavailable, and Refunded — using only neutral language.
**Notes:**

### Step 53 — Wire status changes to trigger the right email
`[ ]` Hook the order-status-update code path to send (or log, locally) the matching email.
**Notes:**

### Step 54 — Test the full notification lifecycle
`[ ]` Run an order through every status and confirm the correct email fires (or logs) at each step.
**Notes:**

---

## SECTION I: Frontend — Public Site

### Step 55 — Build the homepage listing grid
`[ ]` Fetch and display listings from the local API.
**Notes:**

### Step 56 — Build the listing detail page
`[ ]` Render In Stock vs Pre-Order differently — Pre-Order shows the deposit amount and "we'll secure this car for you" copy, never "auction."
**Notes:**

### Step 57 — Build the condition-grade explainer page
`[ ]` Explain condition grades and inspection markings in plain language.
**Notes:**

### Step 58 — Build filtering/search UI
`[ ]` Filter by Model and Listing Type.
**Notes:** Model filter uses canonical catalog names; consider also exposing `vehicle_class` (KEI/SUV/MPV) as a facet — the field is already public.

### Step 59 — Build customer signup/login pages
`[ ]` Connect to the auth endpoints from Section C.
**Notes:**

### Step 60 — Build the checkout flow UI
`[ ]` Branch between full-payment (In Stock) and deposit-only (Pre-Order) checkout.
**Notes:**

### Step 61 — Build the customer order-status page
`[ ]` Show the neutral status labels and relevant next steps.
**Notes:**

### Step 62 — Build static legal pages
`[ ]` Tokushoho and Terms of Service pages with placeholder content marked "TO BE FILLED IN."
**Notes:**

### Step 63 — Responsive/mobile pass **[HUMAN REVIEW]**
`[ ]` Check the full public site on mobile widths; this is a visual judgment call, not something a script can fully verify.
**Notes:**

---

## SECTION J: Frontend — Admin Panel

### Step 64 — Build staff login
`[ ]` Connect to the staff-role auth flow.
**Notes:**

### Step 65 — Build listing management UI
`[ ]` Create/edit listings, upload photos and condition reports, fill in internal sourcing fields.
**Notes:**

### Step 66 — Build order management UI
`[ ]` View orders, advance status (using internal auction terminology where relevant), trigger refunds.
**Notes:**

### Step 67 — Build a "needs action" filtered view
`[ ]` Surface orders awaiting a sourcing result so staff don't have to scan the full list.
**Notes:**

### Step 68 — Admin usability walkthrough **[HUMAN REVIEW]**
`[ ]` Confirm a non-technical staff member could realistically use this UI day-to-day.
**Notes:**

---

## SECTION K: Demo Data

### Step 69 — Seed In Stock demo listings
`[ ]` Create 5 demo In Stock listings with placeholder photos and pricing.
**Notes:** Sample data is all Pre-Order, so fabricate these; keep `model` within the canonical catalog.

### Step 70 — Seed Pre-Order demo listings
`[ ]` Create 10-15 demo Pre-Order listings with condition grades and sample condition reports.
**Notes:** Seed from `docs/study/sample-data.json` (L1-L13) with corrected spellings — "Daihatsu Tanto Exe" (not "Exse"), "Daihatsu Mira e:S" (capital S); skip or supplement L8 (illegible printed-sheet placeholder).

### Step 71 — Seed demo accounts
`[ ]` Create one demo staff account and one demo customer account.
**Notes:**

---

## SECTION L: Local Integration Testing

### Step 72 — Full local end-to-end run
`[ ]` With `sam local start-api`, DynamoDB Local, LocalStack, and the frontend dev server all running together, walk through: browse → create-listing (staff) → checkout → order status → sourcing outcome → refund.
**Notes:**

### Step 73 — Automated end-to-end test suite
`[ ]` Script the full order lifecycle as an automated test, runnable on demand.
**Notes:**

### Step 74 — Automated "no auction leakage" full-stack check
`[ ]` Extend Step 31's API-level test to also scan rendered frontend output for any auction/bid/lot wording, closing the loop between backend and UI.
**Notes:**

---

## SECTION M: Demo Wrap-Up

### Step 75 — Full manual QA pass **[HUMAN REVIEW]**
`[ ]` Click through the entire local demo as a customer and as staff; confirm no auction/bidding language appears anywhere customer-facing.
**Notes:**

### Step 76 — Record walkthroughs
`[ ]` Record or narrate: a full In Stock purchase, a full Pre-Order deposit purchase (both "Car Secured" and "Car Unavailable" outcomes), and the admin workflow.
**Notes:**

### Step 77 — Write the demo handover note
`[ ]` Document assumptions made, decisions taken, and known gaps (e.g. the local-auth-vs-Cognito difference from Step 6).
**Notes:**

### Step 78 — Confirm zero AWS spend occurred
`[ ]` Double-check nothing in Phase 1 touched a real AWS account or incurred any charge.
**Notes:**

### Step 79 — Present the demo package
`[ ]` Deliver the code repository, walkthrough recordings, and handover note together.
**Notes:**

### Step 80 — Await explicit approval
`[ ]` Wait for sign-off before deploying anything to a real AWS account.
**Notes:**

---

## STOP — Do not proceed past this point without explicit approval.
**Step 81 is the first step that touches a real AWS account and can incur cost. Confirm approval before continuing.**

---

## PHASE 2: DEPLOY AND LAUNCH

## SECTION N: AWS Account and First Deployment

### Step 81 — Confirm AWS account and root security
`[ ]` Confirm AWS account access and billing method; enable MFA on the root user.
**Notes:**

### Step 82 — Set up a least-privilege deployment role
`[ ]` Create an IAM user/role scoped to only what `sam deploy` needs, rather than using root or broad admin credentials.
**Notes:**

### Step 83 — Choose the region
`[ ]` Confirm `ap-northeast-1` (Tokyo) as the deployment region for low latency to Japan-based customers.
**Notes:**

### Step 84 — Configure `samconfig.toml`
`[ ]` Set the stack name, region, and deployment parameters for the target environment.
**Notes:**

### Step 85 — Run `sam build`
`[ ]` Build the application artifacts locally before deploying.
**Notes:**

### Step 86 — Run `sam deploy --guided`
`[ ]` Deploy the full stack (API Gateway, Lambda, DynamoDB, S3, Cognito) for the first time.
**Notes:**

### Step 87 — Verify deployed resources match the template
`[ ]` Confirm no manual console changes are needed — everything came from `template.yaml`, so redeploys stay reproducible.
**Notes:**

---

## SECTION O: Domain and SSL (keicarhub.com)

### Step 88 — Confirm domain registration
`[ ]` Verify `keicarhub.com`'s final availability and register it if not already owned (~$12-15/year, unavoidable).
**Notes:**

### Step 89 — Request an ACM certificate for the frontend domain
`[ ]` Request a certificate for `keicarhub.com` and `www.keicarhub.com` in `us-east-1` (required region for CloudFront certificates).
**Notes:**

### Step 90 — Validate the certificate
`[ ]` Add the DNS validation records at the domain's registrar (or Route 53, if used).
**Notes:**

### Step 91 — Create the CloudFront distribution
`[ ]` Point CloudFront at the S3 frontend bucket and attach the validated certificate.
**Notes:**

### Step 92 — Point the domain at CloudFront
`[ ]` Add the DNS record for `keicarhub.com` at the registrar (or a Route 53 hosted zone, optional ~$0.50/month if preferred over external DNS).
**Notes:**

### Step 93 — Set up a custom API domain
`[ ]` Configure `api.keicarhub.com` for API Gateway with its own regional ACM certificate in `ap-northeast-1`.
**Notes:**

### Step 94 — Verify the live site end-to-end
`[ ]` Confirm `https://keicarhub.com` loads and successfully calls the production API domain.
**Notes:**

---

## SECTION P: Production Data Setup

### Step 95 — Confirm the production table starts empty
`[ ]` Verify the deployed DynamoDB table has no leftover demo data.
**Notes:**

### Step 96 — Configure the production Cognito pool
`[ ]` Set up the staff group and any initial staff account in the real User Pool.
**Notes:**

### Step 97 — Configure S3 bucket policy and CORS
`[ ]` Restrict the frontend bucket and any upload bucket to the production origin only.
**Notes:**

---

## SECTION Q: Go-Live Payments

### Step 98 — Confirm legal prerequisites
`[ ]` Confirm the kobutsu license, business registration, and Komoju live merchant account approval are finalized.
**Notes:**

### Step 99 — Store live Komoju credentials securely
`[ ]` Store live API keys in AWS Secrets Manager or SSM Parameter Store — never hardcoded or committed to git.
**Notes:**

### Step 100 — Switch checkout/webhook Lambdas to live mode
`[ ]` Point the checkout and webhook functions at Komoju's live endpoint using the Step 99 credentials.
**Notes:**

### Step 101 — Run one real low-value transaction
`[ ]` Process a real, low-value purchase through the full deposit → refund cycle.
**Notes:**

### Step 102 — Confirm live webhook signature verification
`[ ]` Verify the webhook receiver correctly validates real Komoju signatures in live mode.
**Notes:**

---

## SECTION R: Real Content

### Step 103 — Add real In Stock listings
`[ ]` Add actual current inventory via the admin panel.
**Notes:**

### Step 104 — Add real Pre-Order listings
`[ ]` Add actual current Pre-Order candidates with real condition reports.
**Notes:**

### Step 105 — Finalize the Tokushoho page
`[ ]` Replace placeholder content with final, accurate business information.
**Notes:**

### Step 106 — Finalize the Terms of Service
`[ ]` Replace the draft with legally reviewed final text.
**Notes:**

### Step 107 — Finalize recycling fee figures
`[ ]` Replace placeholder figures with accurate per-vehicle amounts.
**Notes:**

---

## SECTION S: Monitoring, Security, and Cost Control

### Step 108 — Set CloudWatch Logs retention limits
`[ ]` Set a retention period (e.g. 30 days) on all Lambda log groups to avoid unbounded log storage cost.
**Notes:**

### Step 109 — Set up an AWS Budget alert
`[ ]` Create budget alerts (e.g. at $5 and $20/month) to catch unexpected spend early — directly supports the minimal-cost goal.
**Notes:**

### Step 110 — Enable API Gateway throttling
`[ ]` Set sensible rate limits to prevent abuse-driven cost spikes.
**Notes:**

### Step 111 — Review IAM least-privilege roles per Lambda
`[ ]` Confirm each function's execution role grants only the permissions it actually needs.
**Notes:**

### Step 112 — Secure the S3 buckets
`[ ]` Enable encryption, block public access, and serve images only via CloudFront (Origin Access Control).
**Notes:**

### Step 113 — Confirm all secrets are properly stored
`[ ]` Verify Komoju keys and any signing secrets live in Secrets Manager/SSM, never in code or committed config.
**Notes:**

### Step 114 — Enable DynamoDB point-in-time recovery
`[ ]` Turn on PITR for the production table — inexpensive and gives a real restore point.
**Notes:**

---

## SECTION T: Reporting

### Step 115 — Build a sourcing-outcome report
`[ ]` Build a simple staff-only report tracking sourcing success (won vs. lost) over time.
**Notes:**

### Step 116 — Build a weekly revenue/orders view
`[ ]` Confirm the business owner can see weekly orders and revenue at a glance.
**Notes:**

---

## SECTION U: Launch

### Step 117 — Final legal/compliance review
`[ ]` Confirm Tokushoho, Terms of Service, recycling fee disclosures, and kobutsu license number are all accurate and visible.
**Notes:**

### Step 118 — Final full site QA pass **[HUMAN REVIEW]**
`[ ]` Click through the entire live site once more end-to-end before announcing launch.
**Notes:**

### Step 119 — Write the operations handover document
`[ ]` Document how to add a listing, mark a sourcing result, issue a manual refund, and update legal pages.
**Notes:**

### Step 120 — Launch
`[ ]` Announce the site as live.
**Notes:**

---

*Steps 98-102 and 117 depend on the business owner completing legal/registration/approval work in parallel — these cannot be finished by the agent alone. Steps marked **[HUMAN REVIEW]** need a person to look at the result, not just a script's exit code.*
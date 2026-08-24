# Data Model — DynamoDB Single-Table Design (Section B)

> Canonical schema for todo.md **Steps 13-20**. Grounded in the staff study notes (`docs/study/study.md`) and the sample data (`docs/study/sample-data.json`); it supersedes the AI draft at `docs/study/data-model.md` (kept for reference only).
>
> The physical schema is defined once in code — `backend/layers/db/python/db/schema.py` — mirrored by `infra/template.yaml` (`MainTable`) and held in sync by an automated parity test (`backend/layers/db/tests/test_parity_with_template.py`). `scripts/create-local-table.py` creates the DynamoDB Local table from that same module, so template, local table, and test table can never drift apart.

## 1. Principles

1. **One physical table per stage**: `keicarhub-${Stage}-main` (local dev: `keicarhub-local-main`, pytest: `keicarhub-test-main`, prod: `keicarhub-prod-main`).
2. **Lowercase attribute names, always.** `pk`, `sk`, `gsi1pk` … `gsi3sk`. DynamoDB attribute names are case-sensitive; mixing `PK` and `pk` would silently create *two* attributes and break queries. This is locked in — no exceptions anywhere in the codebase.
3. **Public and internal data share one item.** Every staff-only attribute name starts with `internal_`. Public API responses are produced by exactly one generic serializer (`db/serialize.py`) that strips all `internal_*` keys plus storage keys (`pk`/`sk`/`gsi*`). todo.md Step 31's automated "no auction leakage" test targets that single code path — adding a new internal field is automatically covered.
4. **Money**: integer yen as `Number`, field suffix `_yen`. **Time**: ISO 8601 UTC strings (`2026-08-23T09:00:00Z`).
5. **Item collections instead of joins**: child records share the parent's `pk` with a distinct `sk` prefix (`STATUSEVENT#…`, `PAYMENT#…`), so one Query returns an order together with its full status history and payment records.

## 2. Primary key & GSI structure

| Attribute | Type | Purpose |
|---|---|---|
| `pk` (partition key) | S | Entity anchor, e.g. `LISTING#l1`, `ORDER#o1`, `CUSTOMER#c1` |
| `sk` (sort key) | S | Record type within the collection: `METADATA`, `STATUSEVENT#<ts>`, `PAYMENT#<id>` |

Three GSIs, attribute names **shared across entity types** (classic single-table practice — 3 indexes serve every access pattern instead of one per query):

| Index | PK attr | SK attr | Used by |
|---|---|---|---|
| `gsi1` | `gsi1pk` | `gsi1sk` | Public listing browse by type (newest first, ACTIVE); customer lookup by email |
| `gsi2` | `gsi2pk` | `gsi2sk` | Public listing filter by model; customer's order history (newest first); customer lookup by token sub |
| `gsi3` | `gsi3pk` | `gsi3sk` | Staff queues: listings by sourcing status, orders by internal status |

## 3. Entity: Listing

**pk:** `LISTING#<listing_id>` · **sk:** `METADATA`

### Public fields (safe for customer-facing APIs)

| Attribute | Type | Example (from `sample-data.json` L1) | Notes |
|---|---|---|---|
| `listing_id` | String | `l1` | UUID when generated |
| `model` | String | `"Daihatsu Mira Cocoa"` | MUST be a canonical value from the client-approved 28-model catalog (`docs/study/vehicle-catalog.md`) — validated by `db/catalog.py`, never free text |
| `vehicle_class` | String (enum) | `"KEI"` | `KEI` \| `COMPACT` \| `SUV` \| `MPV` — **derived from `model`** by `db/catalog.py` on every create/update; staff never supplies it. 5 catalog models are non-kei: Coo/Mebius/Thor → `MPV`, Terios/Rocky → `SUV` |
| `chassis_code` | String | `"L675S-0095267"` | |
| `grade` | String | `"ココアXスペシャル"` | Japanese trim name as-is |
| `year` | String | `"2012-02"` | Manufacture month |
| `mileage_km` | Number | `165803` | |
| `condition_grade` | Number | `3.5` | Maps from the auction "Score" (study.md §3) |
| `condition_grade_type` | String | `"self-reported by seller, no accident/repair history"` | |
| `exterior_grade` | String\|null | `null` | A/B/C/D scale |
| `interior_grade` | String\|null | `"B"` | A/B/C/D scale |
| `drive` | String | `"2WD"` | `2WD` \| `4WD` |
| `color_code` | String\|null | `"T19"` | Manufacturer paint code |
| `color_name` | String\|null | — | Where legible |
| `seats` | Number\|null | `4` | |
| `equipment` | List\<String\> | `["airbag", "power steering", …]` | Normalized tags, never raw auction icon codes |
| `listing_type` | String (enum) | `"PRE_ORDER"` | `IN_STOCK` \| `PRE_ORDER` — the only listing-type values a customer ever sees |
| `estimated_total_price_yen` | Number | `124202` | Rough Estimate formula (study.md §7); staff transcribe the figure from i-Auc — note the automobile-tax line is a flat deposit only for kei cars, so non-kei estimates differ |
| `photos` | List\<String\> | S3 object keys | Gallery — resolved to presigned GET URLs by the public API (todo.md Step 29) |
| `condition_report_image` | String\|null | S3 object key | Customer-facing name for the auction-sheet scan — never called "auction sheet" publicly; served as a presigned GET URL (Step 29) |
| `status` | String (enum) | `"ACTIVE"` | `ACTIVE` \| `ARCHIVED` (soft delete) |
| `created_at` / `updated_at` | String (ISO 8601) | | |

### Internal fields (staff-only — stripped by `db/serialize.py` before any public response)

| Attribute | Type | Example (L1) | Notes |
|---|---|---|---|
| `internal_auction_site` | String | `"AUCNET Kyoyuzaiko"` | |
| `internal_lot_no` | String | `"78711"` | |
| `internal_times_held` | Number | `2997` | Times the lot has been offered |
| `internal_holding_date` | String (date) | `"2026-08-17"` | |
| `internal_negotiation_deadline` | String (ISO 8601) | `"2026-09-14T23:59"` | The internal "bid deadline" (todo.md Step 19) |
| `internal_bid_mechanism` | String (enum) | `"i-Auc real"` | `Bidding/Realbid` \| `i-Auc real` \| `Negotiation` \| `One price bid` |
| `internal_bid_fee_yen` | Number | `26600` | |
| `internal_target_bid_yen` | Number\|null | `60000` | Maximum staff are authorized to bid (todo.md Step 19 "target bid amount") |
| `internal_wholesale_price_yen` | Number | `55000` | Base vehicle price in the estimate formula |
| `internal_recycling_fee_yen` | Number | `8730` | Per-vehicle — never default it |
| `internal_transportation_fee_yen` | Number\|null | `23475` | Varies by location (study.md §8) |
| `internal_vehicle_location` | String | `"Shizuoka / Hamamatsu-shi"` | |
| `internal_stock_no` | String\|null | `"22765338"` | |
| `internal_ais_inspection_due` | String\|null | `"none"` | |
| `internal_sourcing_status` | String (enum) | `"SOURCING_IN_PROGRESS"` | Listing-level lifecycle: `SOURCING_IN_PROGRESS` \| `WON` \| `LOST` (todo.md Step 38 may extend). Distinct from public `status` and from any order's status |
| `internal_platform_status` | String | `"Applications accepted"` | Raw source-platform status, audit only |
| `internal_inspection_comments` | String\|null | | Free text |
| `internal_cautions` | String\|null | | Free text — may hold Gulliver-style panel data (study.md §6a) |
| `internal_sales_points` | String\|null | | Free text |
| `internal_sourcing_notes` | String\|null | | Deliberately unstructured catch-all (source sites differ in shape) |

### Listing GSIs

| Index | GSI PK | GSI SK | Access pattern |
|---|---|---|---|
| `gsi1` | `LISTINGTYPE#<listing_type>` | `STATUS#<status>#CREATED#<created_at>` | `GET /listings?type=Pre-Order` — public browse, newest first, ACTIVE-only via `begins_with` |
| `gsi2` | `MODEL#<model>` | `LISTING#<listing_id>` | `GET /listings?model=Tanto` — public model filter |
| `gsi3` | `SOURCINGSTATUS#<internal_sourcing_status>` | `LISTING#<listing_id>` | Staff queue, e.g. everything still `SOURCING_IN_PROGRESS` |

## 4. Entity: Customer

**pk:** `CUSTOMER#<customer_id>` · **sk:** `METADATA`

| Attribute | Type | Notes |
|---|---|---|
| `customer_id` | String | UUID when generated |
| `email` | String | Lowercased on write |
| `name` | String | |
| `phone` | String\|null | |
| `cognito_sub` | String | Token `sub` — written at signup, relinked to the real pool sub on first Cognito login (Section C) |
| `created_at` / `updated_at` | String (ISO 8601) | |

| Index | GSI PK | GSI SK | Access pattern |
|---|---|---|---|
| `gsi1` | `EMAIL#<email>` | `CUSTOMER#<customer_id>` | Login / signup conflict check |
| `gsi2` | `SUB#<cognito_sub>` | `CUSTOMER#<cognito_sub>` | `GET /auth/me` — token sub → customer (Section C). **Sparse**: only rows with a linked sub appear |

Email **uniqueness**: the data-access layer pre-checks `gsi1` and the create is conditioned on the item not existing. A same-instant duplicate email across two creates is a theoretical race; acceptable at this scale (documented, revisit if ever needed — the fix would be a dedicated `EMAIL#` uniqueness item in a transaction).

## 5. Entity: Order

**pk:** `ORDER#<order_id>` · **sk:** `METADATA`

| Attribute | Type | Example | Notes |
|---|---|---|---|
| `order_id` | String | `o1` | UUID when generated |
| `customer_id` | String | `c1` | |
| `listing_id` | String | `l1` | |
| `listing_type` | String (enum) | `"PRE_ORDER"` | Copied from the listing at creation — order logic never needs a listing lookup |
| `order_kind` | String (enum) | `"DEPOSIT"` | `FULL_PAYMENT` (In Stock) \| `DEPOSIT` (Pre-Order); must match `listing_type` |
| `deposit_amount_yen` | Number\|null | `18630` | Required for `DEPOSIT` orders |
| `balance_amount_yen` | Number\|null | `null` | Set when the status reaches `WON` ("Car Secured") |
| `total_amount_yen` | Number | `124202` | |
| `internal_status` | String (enum) | `"DEPOSIT_PAID"` | The real lifecycle state — **never returned publicly** |
| `payment_id` | String\|null | | Komoju payment/session id |
| `created_at` / `updated_at` | String (ISO 8601) | | |

The customer-facing status **label is derived, never stored**: `db/orders.js` maps `internal_status` → label in one lookup shared by the order API and the notification email (todo.md Steps 38/71), so the two can't drift.

### Status enum and public labels (single source of truth for Step 38)

| `internal_status` | customer-facing label | Allowed next states |
|---|---|---|
| `DEPOSIT_PAID` | Deposit Received | `SOURCING_IN_PROGRESS`, `LOST` |
| `SOURCING_IN_PROGRESS` | Sourcing In Progress | `WON`, `LOST` |
| `WON` | Car Secured | `BALANCE_DUE` |
| `BALANCE_DUE` | Balance Payment Due | `BALANCE_PAID` |
| `BALANCE_PAID` | Balance Paid | `PREPARING_DELIVERY` |
| `PREPARING_DELIVERY` | Preparing Delivery | `DELIVERED` |
| `DELIVERED` | Delivered | *(terminal)* |
| `LOST` | Car Unavailable | `REFUNDED` |
| `REFUNDED` | Refunded | *(terminal)* |

### Order GSIs

| Index | GSI PK | GSI SK | Access pattern |
|---|---|---|---|
| `gsi2` | `CUSTOMER#<customer_id>` | `ORDER#<created_at>#<order_id>` | Customer's own history, newest first |
| `gsi3` | `ORDERSTATUS#<internal_status>` | `ORDER#<updated_at>#<order_id>` | Staff queue, e.g. all `SOURCING_IN_PROGRESS` awaiting a result. `order_id` in the SK prevents same-instant collisions |

## 6. Entity: Order Status History (audit trail)

**pk:** `ORDER#<order_id>` · **sk:** `STATUSEVENT#<timestamp>`

| Attribute | Type | Notes |
|---|---|---|
| `from_status` | String\|null | `null` on the creation event |
| `to_status` | String | |
| `changed_by` | String | Staff user id, or `"SYSTEM"` for webhook-driven transitions |
| `note` | String\|null | Optional free-text reason |
| `timestamp` | String (ISO 8601) | Also encoded in `sk` → chronological within the collection |

Written **in the same `TransactWriteItems` call** as the order update — the current state and its history can never disagree.

## 7. Entity: Payment Record *(schema fixed now; data-access lands with Komoju, Section F)*

**pk:** `ORDER#<order_id>` · **sk:** `PAYMENT#<payment_id>`

| Attribute | Type | Notes |
|---|---|---|
| `payment_id` | String | Komoju payment/session id |
| `method` | String (enum) | `card` \| `konbini` \| `bank_transfer` \| `paypay` \| `line_pay` |
| `amount_yen` | Number | |
| `payment_kind` | String (enum) | `DEPOSIT` \| `BALANCE` \| `FULL` |
| `status` | String (enum) | `PENDING` \| `SUCCEEDED` \| `FAILED` \| `REFUNDED` |
| `webhook_ref` | String\|null | Raw webhook event id (idempotency/debug) |
| `created_at` | String (ISO 8601) | |

No GSI needed (always reached via the order's item collection). Key builders already exist in `db/keys.py`; the CRUD module arrives with the Komoju integration — no schema change required later.

## 8. Access-pattern summary (maps 1:1 to todo.md API steps)

| todo.md step | Operation | Query |
|---|---|---|
| Step 27 `GET /listings` | Public list/filter | Query `gsi1` `LISTINGTYPE#<type>` (+ `begins_with` ACTIVE), `toPublic` each item |
| Step 27 `GET /listings?model=` | Public model filter | Query `gsi2` `MODEL#<model>`, drop non-ACTIVE, `toPublic` |
| Step 28 `GET /listings/{id}` | Public detail | `GetItem pk=LISTING#<id>, sk=METADATA` → `toPublic` |
| Step 32 `POST /admin/listings` | Staff create | `PutItem` (full public + `internal_*`) with `attribute_not_exists(pk)` |
| Step 33/34 `PUT` / archive | Staff update | Read-modify-write, GSI keys rebuilt from merged values |
| Step 35 `POST /admin/listings/{id}/media` | Staff media upload | Presigned `PutObject` to `MediaBucket` (browser → S3 direct) + `UpdateItem` appends `photos` / sets `condition_report_image` |
| Step 39 `POST /orders` | Create order | `TransactWriteItems`: order METADATA + initial STATUSEVENT |
| Step 40 `GET /orders/{id}` | Customer view | `GetItem` → public shape + derived `status_label` only |
| Step 41 `PUT /admin/orders/{id}/status` | Staff transition | `TransactWriteItems`: conditional update + new STATUSEVENT |
| Step 43 inventory lock | Prevent double-sell | `ConditionExpression` on listing `status = ACTIVE` at write time |
| Step 67/72 staff queue | Needs-action dashboard | Query `gsi3` `ORDERSTATUS#SOURCING_IN_PROGRESS` / `SOURCINGSTATUS#SOURCING_IN_PROGRESS` |

## 9. Worked examples (from `sample-data.json` L1)

Listing item (abridged; keys lowercase per principle 2):

```json
{
  "pk": "LISTING#l1",
  "sk": "METADATA",
  "listing_id": "l1",
  "model": "Daihatsu Mira Cocoa",
  "vehicle_class": "KEI",
  "chassis_code": "L675S-0095267",
  "grade": "ココアXスペシャル",
  "year": "2012-02",
  "mileage_km": 165803,
  "condition_grade": 3.5,
  "condition_grade_type": "self-reported by seller, no accident/repair history",
  "interior_grade": "B",
  "drive": "2WD",
  "color_code": "T19",
  "seats": 4,
  "equipment": ["airbag", "power steering", "TV/nav", "power-folding mirrors"],
  "listing_type": "PRE_ORDER",
  "estimated_total_price_yen": 124202,
  "photos": ["s3://keicarhub-media/l1/photo-1.jpg", "s3://keicarhub-media/l1/photo-2.jpg"],
  "condition_report_image": "s3://keicarhub-media/l1/condition-report.jpg",
  "status": "ACTIVE",
  "created_at": "2026-08-23T09:00:00Z",
  "updated_at": "2026-08-23T09:00:00Z",

  "internal_auction_site": "AUCNET Kyoyuzaiko",
  "internal_lot_no": "78711",
  "internal_times_held": 2997,
  "internal_holding_date": "2026-08-17",
  "internal_negotiation_deadline": "2026-09-14T23:59",
  "internal_bid_mechanism": "i-Auc real",
  "internal_bid_fee_yen": 26600,
  "internal_target_bid_yen": 60000,
  "internal_wholesale_price_yen": 55000,
  "internal_recycling_fee_yen": 8730,
  "internal_transportation_fee_yen": 23475,
  "internal_vehicle_location": "Shizuoka / Hamamatsu-shi",
  "internal_stock_no": "22765338",
  "internal_ais_inspection_due": "none",
  "internal_sourcing_status": "SOURCING_IN_PROGRESS",
  "internal_platform_status": "Applications accepted",
  "internal_inspection_comments": "Eligible for direct-assessment purchase; handover from Sep 14",
  "internal_cautions": null,
  "internal_sales_points": null,
  "internal_sourcing_notes": null,

  "gsi1pk": "LISTINGTYPE#PRE_ORDER",
  "gsi1sk": "STATUS#ACTIVE#CREATED#2026-08-23T09:00:00Z",
  "gsi2pk": "MODEL#Daihatsu Mira Cocoa",
  "gsi2sk": "LISTING#l1",
  "gsi3pk": "SOURCINGSTATUS#SOURCING_IN_PROGRESS",
  "gsi3sk": "LISTING#l1"
}
```

Corresponding order, mid-lifecycle:

```json
{
  "pk": "ORDER#o1",
  "sk": "METADATA",
  "order_id": "o1",
  "customer_id": "c1",
  "listing_id": "l1",
  "listing_type": "PRE_ORDER",
  "order_kind": "DEPOSIT",
  "deposit_amount_yen": 18630,
  "balance_amount_yen": null,
  "total_amount_yen": 124202,
  "internal_status": "DEPOSIT_PAID",
  "payment_id": null,
  "created_at": "2026-08-23T10:00:00Z",
  "updated_at": "2026-08-23T10:00:00Z",

  "gsi2pk": "CUSTOMER#c1",
  "gsi2sk": "ORDER#2026-08-23T10:00:00Z#o1",
  "gsi3pk": "ORDERSTATUS#DEPOSIT_PAID",
  "gsi3sk": "ORDER#2026-08-23T10:00:00Z#o1"
}
```

Its initial status event:

```json
{
  "pk": "ORDER#o1",
  "sk": "STATUSEVENT#2026-08-23T10:00:00Z",
  "from_status": null,
  "to_status": "DEPOSIT_PAID",
  "changed_by": "SYSTEM",
  "note": null,
  "timestamp": "2026-08-23T10:00:00Z"
}
```

## 10. Implementation notes

- **One serializer, one leak test.** `db/serialize.py` (`to_public`) is the only path that produces public shapes; todo.md Step 31 asserts against it plus real endpoint responses. Never hand-copy field lists into handlers.
- **`internal_sourcing_status` (listing) ≠ `internal_status` (order).** A listing can be sourced before any customer deposits on it; the two lifecycles are related but not identical.
- **Keep `internal_sourcing_notes` unstructured.** Source sites differ in shape (study.md §6a found Gulliver's panel-by-panel format); forcing structure would lose data.
- **Transactions for state + history.** `TransactWriteItems` wherever an order and its STATUSEVENT (or a conditional check) are written together — never two separate calls.
- **Casing is locked.** All storage attributes lowercase (principle 2). The parity test plus `db/keys.py` make a mixed-case key nearly impossible to introduce silently.
- **pytest uses its own table** (`keicarhub-test-main`), recreated per run by the db-layer conftest — never the dev table, so the suite can never destroy local data.

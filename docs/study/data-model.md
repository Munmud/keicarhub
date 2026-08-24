# Data Model — Section B: DynamoDB Single-Table Design

This elaborates `todo.md` Section B (Steps 13-20) into a concrete, implementable schema. It reflects the real field structure documented in `study.md` and `sample-data.json`, and enforces the auction-visibility rule at the data-model level, not just in API code.

**Table name:** `keicarhub-main` (single table, one physical DynamoDB table for Listings, Customers, Orders, and Order Status History)

**Design principle — public vs. internal fields live in the same item, split by a naming convention, not separate tables.** Every listing item stores both customer-facing and staff-only attributes together (this matches how the source auction data itself is one record with public and internal parts — see `study.md` Section 11). All internal attribute names are prefixed `internal_`. This makes the "no auction leakage" contract test (todo.md Step 31) trivial to implement generically: the public serializer is simply "strip every key starting with `internal_`" rather than a hand-maintained allow-list that can drift out of sync as fields are added.

---

## 1. Primary Key Structure

| Attribute | Type | Purpose |
|---|---|---|
| `PK` (partition key) | String | Entity identifier, e.g. `LISTING#l1`, `ORDER#o1`, `CUSTOMER#c1` |
| `SK` (sort key) | String | Item type within the entity, e.g. `METADATA`, `STATUSEVENT#2026-08-20T10:00:00Z` |

## 2. Global Secondary Indexes

| Index | GSI PK | GSI SK | Used for |
|---|---|---|---|
| `GSI1` | Varies by entity (see below) | Varies by entity | Public listing browse/filter; customer lookup by email |
| `GSI2` | Varies by entity | Varies by entity | Model-based filtering; orders by customer |
| `GSI3` | Varies by entity | Varies by entity | Staff "needs action" queue; orders by internal status |

Sharing GSI attribute names across entity types (standard single-table practice) keeps this to 3 indexes total instead of one per entity/access-pattern.

---

## 3. Entity: Listing

**PK:** `LISTING#<listing_id>` **SK:** `METADATA`

### Public fields (safe to return from any customer-facing API)

| Attribute | Type | Example (from `sample-data.json` L1) | Notes |
|---|---|---|---|
| `listing_id` | String | `l1` | |
| `model` | String | `"Daihatsu Mira Cocoa"` | Value drawn from the canonical 28-model catalog — see `vehicle-catalog.md`, not a free-text field |
| `vehicle_class` | String (enum) | `"KEI"` | `KEI` \| `COMPACT` \| `SUV` \| `MPV` — see `vehicle-catalog.md` §3. Most of the catalog is `KEI`; Coo/Mebius/Thor are `MPV`, Terios/Rocky are `SUV`. Drives which automobile-tax logic the internal pricing calculation applies. |
| `chassis_code` | String | `"L675S-0095267"` | |
| `grade` | String | `"ココアXスペシャル"` | |
| `year` | String | `"2012-02"` | |
| `mileage_km` | Number | `165803` | |
| `condition_grade` | Number | `3.5` | Maps from auction "Score" — see `study.md` §3 |
| `condition_grade_type` | String | `"self-reported by seller, no accident/repair history"` | |
| `exterior_grade` | String\|null | `null` | A/B/C/D scale |
| `interior_grade` | String\|null | `"B"` | A/B/C/D scale |
| `drive` | String | `"2WD"` | `2WD` \| `4WD` |
| `color_code` | String\|null | `"T19"` | Manufacturer paint code |
| `color_name` | String\|null | — | Human-readable color, where legible |
| `seats` | Number\|null | `4` | |
| `equipment` | List\<String\> | `["airbag", "power steering", ...]` | Normalized equipment tags, not raw auction icon codes |
| `listing_type` | String (enum) | `"PRE_ORDER"` | `IN_STOCK` \| `PRE_ORDER` — the only listing-type values a customer ever sees |
| `estimated_total_price_yen` | Number | `124202` | Built via the Rough Estimate formula, `study.md` §7 |
| `photos` | List\<String\> | S3 object keys | Car photo gallery |
| `condition_report_image` | String\|null | S3 object key | Customer-facing label for the auction sheet scan — never called "auction sheet" in any customer-facing string |
| `status` | String (enum) | `"ACTIVE"` | `ACTIVE` \| `ARCHIVED` |
| `created_at` / `updated_at` | String (ISO 8601) | | |

### Internal fields (staff-only — MUST be stripped before any public response)

| Attribute | Type | Example (L1) | Notes |
|---|---|---|---|
| `internal_auction_site` | String | `"AUCNET Kyoyuzaiko"` | |
| `internal_lot_no` | String | `"78711"` | |
| `internal_times_held` | Number | `2997` | |
| `internal_holding_date` | String (date) | `"2026-08-17"` | |
| `internal_negotiation_deadline` | String (ISO 8601) | `"2026-09-14T23:59"` | Internal name for what todo.md calls the "bid deadline" field |
| `internal_bid_mechanism` | String (enum) | `"i-Auc real"` | `Bidding/Realbid` \| `i-Auc real` \| `Negotiation` \| `One price bid` |
| `internal_bid_fee_yen` | Number | `26600` | |
| `internal_wholesale_price_yen` | Number | `55000` | The base "vehicle price" in the Rough Estimate formula |
| `internal_recycling_fee_yen` | Number | `8730` | Varies per vehicle — never hardcode a default |
| `internal_transportation_fee_yen` | Number\|null | `23475` | Varies heavily by `internal_vehicle_location` — see `study.md` §8 |
| `internal_vehicle_location` | String | `"Shizuoka / Hamamatsu-shi"` | |
| `internal_stock_no` | String\|null | `"22765338 (Sasadori direct-assessment program)"` | |
| `internal_ais_inspection_due` | String\|null | `"none"` | |
| `internal_sourcing_status` | String (enum) | `"DEPOSIT_PAID"` | See Section 5 below — the real internal lifecycle state; distinct from `status` (public ACTIVE/ARCHIVED) |
| `internal_platform_status` | String | `"Applications accepted"` | The raw status string as shown on the source auction platform — kept for reference/audit, never surfaced |
| `internal_inspection_comments` | String\|null | | Free text |
| `internal_cautions` | String\|null | | Free text — may itself contain multi-part panel data per `study.md` §6a (Gulliver-style listings) |
| `internal_sales_points` | String\|null | | Free text |
| `internal_sourcing_notes` | String\|null | | Free-form staff notes, catch-all for anything not in a structured field (deliberately loose per `study.md` §6a's finding that not every source auction site uses the same shape) |

### Listing GSIs

| Index | GSI PK | GSI SK | Access pattern |
|---|---|---|---|
| GSI1 | `LISTINGTYPE#<listing_type>` | `STATUS#<status>#CREATED#<created_at>` | `GET /listings?type=Pre-Order` — public browse, newest first, filterable by type |
| GSI2 | `MODEL#<model>` | `LISTING#<listing_id>` | `GET /listings?model=Tanto` — public filter by model |
| GSI3 | `SOURCINGSTATUS#<internal_sourcing_status>` | `LISTING#<listing_id>` | Staff "needs action" queue — e.g. all listings still `SOURCING_IN_PROGRESS` |

---

## 4. Entity: Customer

**PK:** `CUSTOMER#<customer_id>` **SK:** `METADATA`

| Attribute | Type | Notes |
|---|---|---|
| `customer_id` | String | |
| `email` | String | |
| `name` | String | |
| `phone` | String\|null | |
| `cognito_sub` | String | Links to the Cognito User Pool identity (Section C of todo.md) |
| `created_at` | String (ISO 8601) | |

| Index | GSI PK | GSI SK | Access pattern |
|---|---|---|---|
| GSI1 | `EMAIL#<email>` | `CUSTOMER#<customer_id>` | Look up a customer by email (e.g. during login/signup conflict checks) |

---

## 5. Entity: Order

**PK:** `ORDER#<order_id>` **SK:** `METADATA`

| Attribute | Type | Example | Notes |
|---|---|---|---|
| `order_id` | String | `o1` | |
| `customer_id` | String | `c1` | |
| `listing_id` | String | `l1` | |
| `listing_type` | String (enum) | `"PRE_ORDER"` | Copied onto the order at creation time so order logic doesn't need a listing lookup to know which flow applies |
| `order_kind` | String (enum) | `"DEPOSIT"` | `FULL_PAYMENT` (In Stock) \| `DEPOSIT` (Pre-Order) |
| `deposit_amount_yen` | Number\|null | `18630` | Only set for `DEPOSIT` orders (15% of L1's ¥124,202 estimate, per todo.md's default) |
| `balance_amount_yen` | Number\|null | `105572` | Set once the internal status reaches `WON`/"Car Secured" |
| `total_amount_yen` | Number | `124202` | |
| `internal_status` | String (enum) | `"DEPOSIT_PAID"` | The real internal lifecycle state — see enum table below |
| `customer_status_label` | String (derived) | `"Deposit Received"` | Computed from `internal_status` via the mapping table — never store a raw customer-facing string separately from the source of truth, to avoid the two drifting out of sync |
| `payment_id` | String\|null | Komoju payment/session ID | |
| `created_at` / `updated_at` | String (ISO 8601) | | |

### Internal status enum and its public label mapping

| `internal_status` | `customer_status_label` |
|---|---|
| `DEPOSIT_PAID` | Deposit Received |
| `SOURCING_IN_PROGRESS` | Sourcing In Progress |
| `WON` | Car Secured |
| `BALANCE_DUE` | Balance Payment Due |
| `BALANCE_PAID` | Balance Paid |
| `PREPARING_DELIVERY` | Preparing Delivery |
| `DELIVERED` | Delivered |
| `LOST` | Car Unavailable |
| `REFUNDED` | Refunded |

This table is the single source of truth referenced by todo.md Step 38 and Step 71 — implement it as one shared lookup function used by both the order-status Lambda and the email-notification Lambda, so the two can never fall out of sync with each other.

### Order GSIs

| Index | GSI PK | GSI SK | Access pattern |
|---|---|---|---|
| GSI2 | `CUSTOMER#<customer_id>` | `ORDER#<created_at>#<order_id>` | `GET /orders` (customer's own order history), newest first |
| GSI3 | `ORDERSTATUS#<internal_status>` | `ORDER#<updated_at>` | Staff "needs action" queue — e.g. all orders in `SOURCING_IN_PROGRESS` awaiting a result |

---

## 6. Entity: Order Status History (audit trail)

**PK:** `ORDER#<order_id>` **SK:** `STATUSEVENT#<timestamp>`

| Attribute | Type | Notes |
|---|---|---|
| `from_status` | String\|null | `null` for the initial creation event |
| `to_status` | String | |
| `changed_by` | String | Staff user ID, or `"SYSTEM"` for automated transitions (e.g. the webhook-driven `BALANCE_PAID` transition) |
| `note` | String\|null | Optional free-text reason |
| `timestamp` | String (ISO 8601) | Also encoded in `SK` for natural chronological ordering within the order's item collection |

Storing this under the same `PK` as the order (different `SK` prefix) means a single `Query` on `PK = ORDER#<order_id>` returns both the order's current state (`SK = METADATA`) and its full history (`SK begins_with STATUSEVENT#`) in one request — no join needed.

---

## 7. Entity: Payment Record

**PK:** `ORDER#<order_id>` **SK:** `PAYMENT#<payment_id>`

| Attribute | Type | Notes |
|---|---|---|
| `komoju_payment_id` | String | |
| `method` | String (enum) | `card` \| `konbini` \| `bank_transfer` \| `paypay` \| `line_pay` |
| `amount_yen` | Number | |
| `payment_kind` | String (enum) | `DEPOSIT` \| `BALANCE` \| `FULL` |
| `status` | String (enum) | `PENDING` \| `SUCCEEDED` \| `FAILED` \| `REFUNDED` |
| `webhook_ref` | String\|null | Raw Komoju webhook event ID, for idempotency/debugging |
| `created_at` | String (ISO 8601) | |

Same item-collection benefit as Section 6 — a `Query` on `PK = ORDER#<order_id>` with no `SK` filter returns the order, its full status history, and every payment/refund event together.

---

## 8. Access Pattern Summary (maps directly to todo.md's API steps)

| todo.md step | Operation | Query |
|---|---|---|
| Step 27 `GET /listings` | List/filter public listings | `Query GSI1` on `LISTINGTYPE#<type>`, strip `internal_*` fields |
| Step 28 `GET /listings/{id}` | Single listing detail | `GetItem PK=LISTING#<id>, SK=METADATA`, strip `internal_*` fields |
| Step 32 `POST /admin/listings` | Create listing (staff) | `PutItem` with full public + internal fields |
| Step 39 `POST /orders` | Create order | `PutItem` order + `PutItem` initial status-history event (ideally as one `TransactWriteItems` call) |
| Step 40 `GET /orders/{id}` | Customer order view | `GetItem PK=ORDER#<id>, SK=METADATA`, return `customer_status_label` only, never `internal_status` |
| Step 41 `PUT /admin/orders/{id}/status` | Staff status transition | `TransactWriteItems`: update order `internal_status` + insert new `STATUSEVENT#` item |
| Step 43 inventory lock | Prevent double-sell | `UpdateItem` with a `ConditionExpression` on the listing's `status = ACTIVE` at write time |
| Step 67/72 "needs action" queue | Staff dashboard | `Query GSI3` on `ORDERSTATUS#SOURCING_IN_PROGRESS` |

---

## 9. Worked Example (from `sample-data.json` L1)

```json
{
  "PK": "LISTING#l1",
  "SK": "METADATA",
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
  "internal_wholesale_price_yen": 55000,
  "internal_recycling_fee_yen": 8730,
  "internal_transportation_fee_yen": 23475,
  "internal_vehicle_location": "Shizuoka / Hamamatsu-shi",
  "internal_stock_no": "22765338 (Sasadori direct-assessment program)",
  "internal_ais_inspection_due": "none",
  "internal_sourcing_status": "SOURCING_IN_PROGRESS",
  "internal_platform_status": "Applications accepted",
  "internal_inspection_comments": "Eligible for Sasadori direct-assessment purchase; handover available from Sep 14",
  "internal_cautions": null,
  "internal_sales_points": null,
  "internal_sourcing_notes": null,

  "GSI1PK": "LISTINGTYPE#PRE_ORDER",
  "GSI1SK": "STATUS#ACTIVE#CREATED#2026-08-23T09:00:00Z",
  "GSI2PK": "MODEL#Daihatsu Mira Cocoa",
  "GSI2SK": "LISTING#l1",
  "GSI3PK": "SOURCINGSTATUS#SOURCING_IN_PROGRESS",
  "GSI3SK": "LISTING#l1"
}
```

Corresponding order, mid-lifecycle:

```json
{
  "PK": "ORDER#o1",
  "SK": "METADATA",
  "order_id": "o1",
  "customer_id": "c1",
  "listing_id": "l1",
  "listing_type": "PRE_ORDER",
  "order_kind": "DEPOSIT",
  "deposit_amount_yen": 18630,
  "balance_amount_yen": null,
  "total_amount_yen": 124202,
  "internal_status": "DEPOSIT_PAID",
  "customer_status_label": "Deposit Received",
  "payment_id": "komoju_pay_abc123",
  "created_at": "2026-08-23T10:00:00Z",
  "updated_at": "2026-08-23T10:00:00Z",

  "GSI2PK": "CUSTOMER#c1",
  "GSI2SK": "ORDER#2026-08-23T10:00:00Z#o1",
  "GSI3PK": "ORDERSTATUS#DEPOSIT_PAID",
  "GSI3SK": "ORDER#2026-08-23T10:00:00Z"
}
```

---

## 10. Implementation Notes for the Agent

- Build the public-response serializer as a generic "strip all `internal_*` keys" function once, in the shared data-access layer (todo.md Step 16), and reuse it everywhere a listing or order is returned publicly — this is what makes Step 31's automated "no auction leakage" test meaningful, since there's exactly one code path to test rather than one per endpoint.
- `internal_sourcing_status` (on the Listing) and `internal_status` (on the Order) are deliberately separate: a listing can be actively sourced before any customer has even placed a deposit on it, so the listing's own lifecycle isn't identical to any one order's lifecycle.
- Keep `internal_sourcing_notes` as an unstructured catch-all field rather than trying to force every auction site's data into the same structured columns — `study.md` §6a already found one source (Gulliver One Price) with a meaningfully different shape (panel-by-panel condition list, multi-location touring schedule), and there will likely be more variation as new auction sites get added.
- Use `TransactWriteItems` (not two separate calls) anywhere an order and its status-history event are written together, so the two can never go out of sync if one write fails.

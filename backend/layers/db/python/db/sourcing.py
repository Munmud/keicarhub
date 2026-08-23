"""INTERNAL sourcing helpers (todo.md Step 19) — the ONLY module allowed to read or
write auction/sourcing internals. Keeping them here (not in db.listings) means
proving they never reach public code paths (todo.md Steps 31/74) is a matter of
checking imports of THIS module, not hunting scattered calls.
"""

from boto3.dynamodb.conditions import Key

from . import keys
from .errors import NotFoundError, ValidationError
from .listings import now_iso

# Listing-level sourcing lifecycle (docs/data-model.md §3) — distinct from any
# order's internal_status.
SOURCING_STATUSES = ["SOURCING_IN_PROGRESS", "WON", "LOST"]

# Every internal_* field a staff member may maintain. internal_sourcing_status is
# managed ONLY via update_sourcing_status (it moves the item between staff queues).
SOURCING_FIELDS = [
    "internal_auction_site", "internal_lot_no", "internal_times_held", "internal_holding_date",
    "internal_negotiation_deadline", "internal_bid_mechanism", "internal_bid_fee_yen",
    "internal_target_bid_yen", "internal_wholesale_price_yen", "internal_recycling_fee_yen",
    "internal_transportation_fee_yen", "internal_vehicle_location", "internal_stock_no",
    "internal_ais_inspection_due", "internal_sourcing_status", "internal_platform_status",
    "internal_inspection_comments", "internal_cautions", "internal_sales_points",
    "internal_sourcing_notes",
]


def _fetch_listing(table, listing_id):
    item = table.get_item(Key=keys.listing_keys(listing_id)).get("Item")
    if item is None:
        raise NotFoundError(f"listing {listing_id} not found")
    return item


# Staff view: ONLY listing_id + internal_* — no public listing data passes through here.
def _sourcing_view(item):
    view = {"listing_id": item["listing_id"]}
    for field in SOURCING_FIELDS:
        if field in item:
            view[field] = item[field]
    return view


def get_sourcing(table, listing_id):
    item = table.get_item(Key=keys.listing_keys(listing_id)).get("Item")
    if item is None:
        return None
    return _sourcing_view(item)


def update_sourcing(table, listing_id, patch):
    bad = [k for k in patch if not k.startswith("internal_")]
    if bad:
        raise ValidationError(
            f"update_sourcing accepts internal_* fields only (got: {', '.join(bad)}) "
            "— use db/listings for public fields"
        )
    if "internal_sourcing_status" in patch:
        raise ValidationError("use update_sourcing_status to change internal_sourcing_status")
    current = _fetch_listing(table, listing_id)
    item = {**current, **patch, "updated_at": now_iso()}
    table.put_item(Item=item)
    return _sourcing_view(item)


# Moves the listing between staff queues — rebuilds gsi3 atomically with the value.
def update_sourcing_status(table, listing_id, status):
    if status not in SOURCING_STATUSES:
        raise ValidationError(
            f"internal_sourcing_status must be one of: {' | '.join(SOURCING_STATUSES)}"
        )
    current = _fetch_listing(table, listing_id)
    item = {
        **current,
        "internal_sourcing_status": status,
        "updated_at": now_iso(),
        **keys.listing_gsi3(status, listing_id),
    }
    table.put_item(Item=item)
    return item


# Staff queue (todo.md Step 67): gsi3 — FULL items, internals included; staff-only
# by construction. Never wire this to a public route.
def list_listings_by_sourcing_status(table, status):
    if status not in SOURCING_STATUSES:
        raise ValidationError(
            f"internal_sourcing_status must be one of: {' | '.join(SOURCING_STATUSES)}"
        )
    return (
        table.query(
            IndexName="gsi3",
            KeyConditionExpression=Key("gsi3pk").eq(f"SOURCINGSTATUS#{status}"),
        ).get("Items")
        or []
    )

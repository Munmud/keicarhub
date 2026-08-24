"""Listings data-access (todo.md Step 16). Public reads go through to_public(); staff
paths pass include_internal=True. Sourcing internals are managed ONLY by db.sourcing —
this module refuses to patch internal_* fields.
"""

import uuid
from datetime import datetime, timezone

from boto3.dynamodb.conditions import Key
from botocore.exceptions import ClientError

from . import catalog, keys
from .errors import NotFoundError, ValidationError
from .serialize import to_public

LISTING_TYPES = ["IN_STOCK", "PRE_ORDER"]
LISTING_STATUSES = ["ACTIVE", "ARCHIVED"]
REQUIRED_FIELDS = ["model", "listing_type", "estimated_total_price_yen"]

# Public (customer-visible) fields an admin may create/patch by name.
# vehicle_class is deliberately absent — it is always derived from the model.
UPDATABLE_PUBLIC_FIELDS = [
    "model", "chassis_code", "grade", "year", "mileage_km", "condition_grade",
    "condition_grade_type", "exterior_grade", "interior_grade", "drive", "color_code",
    "color_name", "seats", "equipment", "listing_type", "estimated_total_price_yen",
    "photos", "condition_report_image", "status",
]


def now_iso():
    """JS-compatible UTC ISO-8601: millisecond precision, Z suffix (SK string ordering)."""
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def _build_item(data):
    for field in REQUIRED_FIELDS:
        if field not in data:
            raise ValidationError(f"missing required field: {field}")
    if data["listing_type"] not in LISTING_TYPES:
        raise ValidationError(f"listing_type must be one of: {' | '.join(LISTING_TYPES)}")
    if not catalog.is_known_model(data["model"]):
        raise ValidationError(
            f"model '{data['model']}' is not in the canonical catalog "
            "(docs/study/vehicle-catalog.md)"
        )
    status = data.get("status") or "ACTIVE"
    if status not in LISTING_STATUSES:
        raise ValidationError(f"status must be one of: {' | '.join(LISTING_STATUSES)}")
    listing_id = data.get("listing_id") or str(uuid.uuid4())
    created_at = data.get("created_at") or now_iso()
    sourcing_status = data.get("internal_sourcing_status") or "SOURCING_IN_PROGRESS"
    return {
        **data,
        "listing_id": listing_id,
        # derived from the model — a staff-supplied value never wins
        "vehicle_class": catalog.vehicle_class_of(data["model"]),
        "status": status,
        "created_at": created_at,
        "updated_at": created_at,
        "internal_sourcing_status": sourcing_status,
        **keys.listing_keys(listing_id),
        **keys.listing_gsi1(data["listing_type"], status, created_at),
        **keys.listing_gsi2(data["model"], listing_id),
        **keys.listing_gsi3(sourcing_status, listing_id),
    }


def create_listing(table, data):
    item = _build_item(data)
    try:
        table.put_item(Item=item, ConditionExpression="attribute_not_exists(pk)")
    except ClientError as err:
        if err.response["Error"]["Code"] == "ConditionalCheckFailedException":
            raise ValidationError(f"listing {item['listing_id']} already exists") from err
        raise
    return item


def get_listing(table, listing_id, include_internal=False):
    item = table.get_item(Key=keys.listing_keys(listing_id)).get("Item")
    if item is None:
        return None
    return item if include_internal else to_public(item)


def _fetch_item(table, listing_id):
    item = table.get_item(Key=keys.listing_keys(listing_id)).get("Item")
    if item is None:
        raise NotFoundError(f"listing {listing_id} not found")
    return item


# Read-modify-write keeps the composite GSI keys coherent with the item body.
# Staff-only writes at keicarhub scale — last-write-wins is acceptable and simplest.
def update_listing(table, listing_id, patch):
    bad_keys = [k for k in patch if k.startswith("internal_")]
    if bad_keys:
        raise ValidationError(
            f"internal_* fields are managed by db/sourcing.py (got: {', '.join(bad_keys)})"
        )
    current = _fetch_item(table, listing_id)
    merged = dict(current)
    for field in UPDATABLE_PUBLIC_FIELDS:
        if field in patch:
            merged[field] = patch[field]
    if merged["listing_type"] not in LISTING_TYPES:
        raise ValidationError(f"listing_type must be one of: {' | '.join(LISTING_TYPES)}")
    if merged["status"] not in LISTING_STATUSES:
        raise ValidationError(f"status must be one of: {' | '.join(LISTING_STATUSES)}")
    item = {
        **merged,
        "updated_at": now_iso(),
        # re-derived from the (possibly patched) model — patches of it are ignored
        "vehicle_class": catalog.vehicle_class_of(merged["model"]),
        **keys.listing_keys(listing_id),
        **keys.listing_gsi1(merged["listing_type"], merged["status"], merged["created_at"]),
        **keys.listing_gsi2(merged["model"], listing_id),
        # gsi3 (sourcing queue) intentionally untouched — owned by db/sourcing.py
    }
    table.put_item(Item=item)
    return item


# Soft delete — archived listings vanish from public lists but stay gettable (audit/history).
def archive_listing(table, listing_id):
    return update_listing(table, listing_id, {"status": "ARCHIVED"})


# Public browse (todo.md Step 27): gsi1, status-filtered, newest first.
def list_listings(table, listing_type=None, status="ACTIVE", limit=None):
    if listing_type not in LISTING_TYPES:
        raise ValidationError(f"type must be one of: {' | '.join(LISTING_TYPES)}")
    kwargs = {
        "IndexName": "gsi1",
        "KeyConditionExpression": Key("gsi1pk").eq(f"LISTINGTYPE#{listing_type}")
        & Key("gsi1sk").begins_with(f"STATUS#{status}#"),
        "ScanIndexForward": False,  # newest first
    }
    if limit:
        kwargs["Limit"] = limit
    items = table.query(**kwargs).get("Items") or []
    return [to_public(i) for i in items]


# Public model filter (todo.md Step 27): gsi2 then drop non-ACTIVE client-side.
def list_listings_by_model(table, model):
    items = (
        table.query(
            IndexName="gsi2",
            KeyConditionExpression=Key("gsi2pk").eq(f"MODEL#{model}"),
        ).get("Items")
        or []
    )
    return [to_public(i) for i in items if i.get("status") == "ACTIVE"]

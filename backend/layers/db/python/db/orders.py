"""Orders data-access + status machine (todo.md Step 17).

The status enum, its public labels, and the allowed-transition map below are the
single source of truth for todo.md Steps 38 and 71 — the order-status Lambda and
the email-notification Lambda both import THIS module so they can never diverge.

NOTE: transactions go through table.meta.client (resource Tables have no transact
helper). Modern botocore (>= ~1.40) auto-marshals plain Python values in client-level
DynamoDB ops (AttributeValue "document type" support) — pass PLAIN dicts; pre-serializing
with TypeSerializer gets them double-wrapped as M-maps and rejected by DynamoDB.
"""

import uuid
from datetime import datetime, timezone

from boto3.dynamodb.conditions import Key
from botocore.exceptions import ClientError

from . import keys
from .errors import ConflictError, NotFoundError, ValidationError
from .serialize import to_public

# internal_status -> what the customer sees on their order page.
ORDER_STATUS_LABELS = {
    "DEPOSIT_PAID": "Deposit Received",
    "SOURCING_IN_PROGRESS": "Sourcing In Progress",
    "WON": "Car Secured",
    "BALANCE_DUE": "Balance Payment Due",
    "BALANCE_PAID": "Balance Paid",
    "PREPARING_DELIVERY": "Preparing Delivery",
    "DELIVERED": "Delivered",
    "LOST": "Car Unavailable",
    "REFUNDED": "Refunded",
}

# Which transitions staff may perform from each state (docs/data-model.md §5).
ALLOWED_TRANSITIONS = {
    "DEPOSIT_PAID": ["SOURCING_IN_PROGRESS", "LOST"],
    "SOURCING_IN_PROGRESS": ["WON", "LOST"],
    "WON": ["BALANCE_DUE"],
    "BALANCE_DUE": ["BALANCE_PAID"],
    "BALANCE_PAID": ["PREPARING_DELIVERY"],
    "PREPARING_DELIVERY": ["DELIVERED"],
    "DELIVERED": [],
    "LOST": ["REFUNDED"],
    "REFUNDED": [],
}

ORDER_KIND_FOR_TYPE = {"IN_STOCK": "FULL_PAYMENT", "PRE_ORDER": "DEPOSIT"}


def now_iso():
    """JS-compatible UTC ISO-8601: millisecond precision, Z suffix (SK string ordering)."""
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def public_order(item):
    """Customer-safe order shape: public fields + the DERIVED label (never stored —
    deriving it here is what keeps Step 38's table and reality in lockstep)."""
    return {
        **to_public(item),
        "status_label": ORDER_STATUS_LABELS.get(item.get("internal_status"), "Processing"),
    }


def create_order(table, data):
    expected_kind = ORDER_KIND_FOR_TYPE.get(data.get("listing_type"))
    if not expected_kind:
        raise ValidationError("listing_type must be IN_STOCK or PRE_ORDER")
    if data.get("order_kind") != expected_kind:
        raise ValidationError(
            f"listing_type {data['listing_type']} requires order_kind {expected_kind}"
        )
    if not data.get("customer_id") or not data.get("listing_id"):
        raise ValidationError("customer_id and listing_id are required")
    if not isinstance(data.get("total_amount_yen"), (int, float)) or isinstance(
        data.get("total_amount_yen"), bool
    ):
        raise ValidationError("total_amount_yen (Number) is required")
    if data["order_kind"] == "DEPOSIT" and not (data.get("deposit_amount_yen") or 0) > 0:
        raise ValidationError("deposit_amount_yen (Number) is required for DEPOSIT orders")
    initial_status = data.get("internal_status") or "DEPOSIT_PAID"
    if initial_status not in ORDER_STATUS_LABELS:
        raise ValidationError(f"unknown status: {initial_status}")

    order_id = data.get("order_id") or str(uuid.uuid4())
    created_at = data.get("created_at") or now_iso()
    order = {
        "order_id": order_id,
        "customer_id": data["customer_id"],
        "listing_id": data["listing_id"],
        "listing_type": data["listing_type"],
        "order_kind": data["order_kind"],
        "deposit_amount_yen": data.get("deposit_amount_yen"),
        "balance_amount_yen": data.get("balance_amount_yen"),
        "total_amount_yen": data["total_amount_yen"],
        "internal_status": initial_status,
        "payment_id": data.get("payment_id"),
        "created_at": created_at,
        "updated_at": created_at,
        **keys.order_keys(order_id),
        **keys.order_gsi2(data["customer_id"], created_at, order_id),
        **keys.order_gsi3(initial_status, created_at, order_id),
    }
    event = {
        **keys.status_event_keys(order_id, created_at),
        "from_status": None,
        "to_status": initial_status,
        "changed_by": data.get("changed_by") or "SYSTEM",
        "note": data.get("note"),
        "timestamp": created_at,
    }
    # ONE transaction: the order and its first status event can never disagree.
    try:
        table.meta.client.transact_write_items(
            TransactItems=[
                {
                    "Put": {
                        "TableName": table.name,
                        "Item": order,
                        "ConditionExpression": "attribute_not_exists(pk)",
                    }
                },
                {
                    "Put": {
                        "TableName": table.name,
                        "Item": event,
                        "ConditionExpression": "attribute_not_exists(pk)",
                    }
                },
            ]
        )
    except ClientError as err:
        if err.response["Error"]["Code"] == "TransactionCanceledException":
            raise ValidationError(f"order {order_id} already exists") from err
        raise
    return {"order": order, "event": event}


def get_order(table, order_id, include_internal=False):
    item = table.get_item(Key=keys.order_keys(order_id)).get("Item")
    if item is None:
        return None
    return item if include_internal else public_order(item)


# Customer's own history (todo.md Step 40): gsi2, newest first, customer-safe shape.
def list_orders_by_customer(table, customer_id):
    items = (
        table.query(
            IndexName="gsi2",
            KeyConditionExpression=Key("gsi2pk").eq(f"CUSTOMER#{customer_id}"),
            ScanIndexForward=False,
        ).get("Items")
        or []
    )
    return [public_order(i) for i in items]


# Staff queue by internal status (todo.md Step 67): FULL items — internal_status
# included. Staff-only by construction; never wire this to a public route.
def list_orders_by_status(table, status):
    if status not in ORDER_STATUS_LABELS:
        raise ValidationError(f"unknown status: {status}")
    return (
        table.query(
            IndexName="gsi3",
            KeyConditionExpression=Key("gsi3pk").eq(f"ORDERSTATUS#{status}"),
            ScanIndexForward=False,
        ).get("Items")
        or []
    )


# Chronological audit trail — ascending SK within the order's item collection.
def get_order_status_history(table, order_id):
    return (
        table.query(
            KeyConditionExpression=Key("pk").eq(f"ORDER#{order_id}")
            & Key("sk").begins_with("STATUSEVENT#"),
        ).get("Items")
        or []
    )


# Staff status transition (todo.md Step 41): validates against ALLOWED_TRANSITIONS,
# then updates the order AND appends the STATUSEVENT in one conditional transaction.
def transition_status(table, order_id, to_status, changed_by="SYSTEM", note=None):
    if to_status not in ORDER_STATUS_LABELS:
        raise ValidationError(f"unknown status: {to_status}")
    current = table.get_item(Key=keys.order_keys(order_id)).get("Item")
    if current is None:
        raise NotFoundError(f"order {order_id} not found")
    from_status = current["internal_status"]
    allowed = ALLOWED_TRANSITIONS.get(from_status) or []
    if to_status not in allowed:
        raise ValidationError(
            f"invalid transition {from_status} → {to_status}; "
            f"allowed: {' | '.join(allowed) or '(terminal state)'}"
        )

    timestamp = now_iso()
    updated = {
        **current,
        "internal_status": to_status,
        "updated_at": timestamp,
        **keys.order_gsi3(to_status, timestamp, order_id),
    }
    event = {
        **keys.status_event_keys(order_id, timestamp),
        "from_status": from_status,
        "to_status": to_status,
        "changed_by": changed_by,
        "note": note,
        "timestamp": timestamp,
    }
    try:
        table.meta.client.transact_write_items(
            TransactItems=[
                {
                    "Update": {
                        "TableName": table.name,
                        "Key": keys.order_keys(order_id),
                        "UpdateExpression": (
                            "SET internal_status = :s, updated_at = :u, gsi3pk = :p, gsi3sk = :k"
                        ),
                        # concurrent staff edits → conflict, never clobber
                        "ConditionExpression": "internal_status = :from",
                        "ExpressionAttributeValues": {
                            ":s": to_status,
                            ":u": timestamp,
                            ":p": f"ORDERSTATUS#{to_status}",
                            ":k": f"ORDER#{timestamp}#{order_id}",
                            ":from": from_status,
                        },
                    }
                },
                {
                    "Put": {
                        "TableName": table.name,
                        "Item": event,
                        "ConditionExpression": "attribute_not_exists(pk)",  # same-ms collision → fail loudly
                    }
                },
            ]
        )
    except ClientError as err:
        if err.response["Error"]["Code"] == "TransactionCanceledException":
            raise ConflictError(
                f"order {order_id} was changed concurrently — reload and retry"
            ) from err
        raise
    return updated


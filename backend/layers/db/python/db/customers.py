"""Customers data-access (todo.md Step 18). Emails are lowercased everywhere (write
AND lookup) so identity is case-insensitive end to end.
"""

import re
import uuid

from boto3.dynamodb.conditions import Key
from botocore.exceptions import ClientError

from . import keys
from .errors import NotFoundError, ValidationError
from .serialize import to_public
from .listings import now_iso

EMAIL_RE = re.compile(r"^[^\s@]+@[^\s@]+\.[^\s@]+$")
UPDATABLE_FIELDS = ["email", "name", "phone"]


def create_customer(table, data):
    if not data.get("email") or not EMAIL_RE.match(str(data["email"])):
        raise ValidationError("a valid email is required")
    if not data.get("name"):
        raise ValidationError("name is required")

    email = str(data["email"]).lower()
    existing = get_customer_by_email(table, email)
    if existing:
        raise ValidationError(f"customer with email {email} already exists")
    customer_id = data.get("customer_id") or str(uuid.uuid4())
    created_at = data.get("created_at") or now_iso()
    item = {
        "customer_id": customer_id,
        "email": email,
        "name": data["name"],
        "phone": data.get("phone"),
        "cognito_sub": data.get("cognito_sub"),  # linked in Section C (auth)
        "created_at": created_at,
        "updated_at": created_at,
        **keys.customer_keys(customer_id),
        **keys.customer_gsi1(email, customer_id),
    }
    try:
        table.put_item(Item=item, ConditionExpression="attribute_not_exists(pk)")
    except ClientError as err:
        if err.response["Error"]["Code"] == "ConditionalCheckFailedException":
            raise ValidationError(f"customer with email {email} already exists") from err
        raise
    return item


def get_customer(table, customer_id, include_internal=False):
    item = table.get_item(Key=keys.customer_keys(customer_id)).get("Item")
    if item is None:
        return None
    return item if include_internal else to_public(item)


# Case-insensitive by construction — the key builder lowercases the input (gsi1).
def get_customer_by_email(table, email):
    if not email:
        return None
    items = (
        table.query(
            IndexName="gsi1",
            KeyConditionExpression=Key("gsi1pk").eq(f"EMAIL#{str(email).lower()}"),
        ).get("Items")
        or []
    )
    return items[0] if items else None  # None when unknown


# Read-modify-write: simplest correct way to rebuild the email GSI on change.
def update_customer(table, customer_id, patch):
    current = table.get_item(Key=keys.customer_keys(customer_id)).get("Item")
    if current is None:
        raise NotFoundError(f"customer {customer_id} not found")
    merged = dict(current)
    for field in UPDATABLE_FIELDS:
        if field in patch:
            merged[field] = patch[field]
    email = str(merged["email"]).lower()
    if not EMAIL_RE.match(email):
        raise ValidationError("a valid email is required")
    item = {
        **merged,
        "email": email,
        "updated_at": now_iso(),
        **keys.customer_keys(customer_id),
        **keys.customer_gsi1(email, customer_id),
    }
    table.put_item(Item=item)
    return item

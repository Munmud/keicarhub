"""Public listings API (todo.md Steps 27-29) — one function, two open routes:

  GET /listings          ?type=IN_STOCK|PRE_ORDER  ?model=<canonical name>  ?limit=N
  GET /listings/{id}

Public surface only: data comes from db.listings (already to_public-stripped) and
db.catalog — the internal-only sourcing helpers are NEVER imported here, which
todo.md Step 31's contract test enforces. Stored media values stay BARE S3 object
keys (docs/data-model.md §3); this API resolves them to presigned GET URLs at the
edge (Step 29) — presigning is an offline computation, so LocalStack is only needed
when the URLs are actually fetched. ARCHIVED listings 404 on detail and never
appear in lists.
"""

import decimal
import json
import os

import boto3
from botocore.config import Config

from db import catalog, listings
from db.client import create_resource
from db.errors import ValidationError

URL_EXPIRY_SECONDS = 3600


class _JsonEncoder(json.JSONEncoder):
    """DynamoDB returns numbers as Decimal — json.dumps chokes on it. Keep the
    JSON number type (int when integral, float otherwise), don't stringify."""

    def default(self, o):
        if isinstance(o, decimal.Decimal):
            return int(o) if o == o.to_integral_value() else float(o)
        return super().default(o)


def _response(status_code, payload):
    return {
        "statusCode": status_code,
        "headers": {"content-type": "application/json"},
        "body": json.dumps(payload, cls=_JsonEncoder),
    }


def _table():
    # '' (prod) means "no override" — the SDK uses the real AWS endpoint.
    resource = create_resource(endpoint_url=os.environ.get("DYNAMO_ENDPOINT"))
    return resource.Table(os.environ["TABLE_NAME"])


def _s3_client():
    # Same endpoint-override contract as DYNAMO_ENDPOINT: '' (prod) -> real S3.
    options = {"region_name": os.environ.get("AWS_REGION") or "ap-northeast-1"}
    endpoint = os.environ.get("S3_ENDPOINT")
    if endpoint:
        options["endpoint_url"] = endpoint
    if os.environ.get("AWS_ACCESS_KEY_ID"):
        options["aws_access_key_id"] = os.environ["AWS_ACCESS_KEY_ID"]
        options["aws_secret_access_key"] = os.environ["AWS_SECRET_ACCESS_KEY"]
    return boto3.client("s3", config=Config(signature_version="s3v4"), **options)


def _media_url(client, key):
    return client.generate_presigned_url(
        "get_object",
        Params={"Bucket": os.environ["MEDIA_BUCKET"], "Key": key},
        ExpiresIn=URL_EXPIRY_SECONDS,
    )


def _resolve_images(item, client):
    out = dict(item)
    if out.get("photos"):
        out["photos"] = [_media_url(client, key) for key in out["photos"]]
    if out.get("condition_report_image"):
        out["condition_report_image"] = _media_url(client, out["condition_report_image"])
    return out


def _browse_all_types(table):
    # Homepage grid: both listing types merged, newest first (gsi1 per type,
    # then a client-side merge — only two partitions, demo-scale friendly).
    items = []
    for listing_type in listings.LISTING_TYPES:
        items.extend(listings.list_listings(table, listing_type=listing_type))
    return sorted(items, key=lambda item: item["created_at"], reverse=True)


def _parse_limit(raw):
    try:
        limit = int(raw)
    except (TypeError, ValueError) as err:
        raise ValidationError(f"limit must be a positive integer (got '{raw}')") from err
    if limit < 1:
        raise ValidationError(f"limit must be a positive integer (got '{raw}')")
    return limit


def _list(query):
    listing_type = query.get("type") or None
    model = query.get("model") or None

    if listing_type is not None and listing_type not in listings.LISTING_TYPES:
        raise ValidationError(
            f"listing_type must be one of: {' | '.join(listings.LISTING_TYPES)}"
        )
    if model is not None and not catalog.is_known_model(model):
        raise ValidationError(
            f"model '{model}' is not in the canonical catalog (docs/study/vehicle-catalog.md)"
        )

    table = _table()
    if model:
        items = listings.list_listings_by_model(table, model)
        if listing_type:
            items = [i for i in items if i["listing_type"] == listing_type]
    elif listing_type:
        items = listings.list_listings(table, listing_type=listing_type)
    else:
        items = _browse_all_types(table)

    if query.get("limit"):
        items = items[: _parse_limit(query["limit"])]

    client = _s3_client()
    items = [_resolve_images(item, client) for item in items]
    return _response(200, {"items": items, "count": len(items)})


def _detail(listing_id):
    item = listings.get_listing(_table(), listing_id)
    if item is None or item.get("status") == "ARCHIVED":
        # same body for unknown and archived — archived listings simply don't exist publicly
        return _response(404, {"error": f"listing {listing_id} not found"})
    return _response(200, _resolve_images(item, _s3_client()))


def handler(event, context):
    try:
        listing_id = ((event or {}).get("pathParameters") or {}).get("id")
        if listing_id:
            return _detail(listing_id)
        return _list((event or {}).get("queryStringParameters") or {})
    except ValidationError as err:
        return _response(400, {"error": str(err)})
    except Exception as err:  # noqa: BLE001 — catch-all mirrors signup/me
        return _response(500, {"error": str(err)})

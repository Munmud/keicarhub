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
import importlib.util
import json
import os
from pathlib import Path

import boto3
from botocore.config import Config
from pydantic import ValidationError as PydanticValidationError

from db import listings
from db.client import create_resource
from db.errors import ValidationError

# Colocated pydantic contracts, loaded under a UNIQUE module name — resolves both
# in Lambda (flat /var/task) and under pytest's importlib-mode sibling loads
# (functions share the models.py basename, so a bare `import models` would collide).
_MODELS_SPEC = importlib.util.spec_from_file_location(
    "keicarhub_public_listings_models", str(Path(__file__).resolve().parent / "models.py")
)
models = importlib.util.module_from_spec(_MODELS_SPEC)
_MODELS_SPEC.loader.exec_module(models)

URL_EXPIRY_SECONDS = 3600


class _JsonEncoder(json.JSONEncoder):
    """Belt-and-braces over model_dump(mode="json"): any Decimal reaching the
    encoder via an extra (undeclared) field still serializes as a JSON number."""

    def default(self, o):
        if isinstance(o, decimal.Decimal):
            return int(o) if o == o.to_integral_value() else float(o)
        return super().default(o)


def _format_validation_error(err):
    # "field: message; field: message" — keeps the public field names (listing_type,
    # model, limit) in 400 bodies, matching the tested contract.
    parts = []
    for error in err.errors():
        loc = ".".join(str(piece) for piece in error["loc"])
        parts.append(f"{loc}: {error['msg']}")
    return "; ".join(parts)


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


def _list(raw_query):
    # Single validation point: catalog/type/limit rules live in models.py (pydantic)
    # and are mirrored into docs/openapi.yaml by scripts/generate_openapi.py.
    query = models.ListingsQuery.model_validate(raw_query or {})

    table = _table()
    if query.model:
        items = listings.list_listings_by_model(table, query.model)
        if query.listing_type:
            items = [i for i in items if i["listing_type"] == query.listing_type]
    elif query.listing_type:
        items = listings.list_listings(table, listing_type=query.listing_type)
    else:
        items = _browse_all_types(table)

    if query.limit:
        items = items[: query.limit]

    client = _s3_client()
    items = [_resolve_images(item, client) for item in items]
    payload = models.ListingsResponse.model_validate({"items": items, "count": len(items)})
    return _response(200, payload.model_dump(mode="json"))


def _detail(listing_id):
    item = listings.get_listing(_table(), listing_id)
    if item is None or item.get("status") == "ARCHIVED":
        # same body for unknown and archived — archived listings simply don't exist publicly
        return _response(404, {"error": f"listing {listing_id} not found"})
    payload = models.ListingPublic.model_validate(_resolve_images(item, _s3_client()))
    return _response(200, payload.model_dump(mode="json"))


def handler(event, context):
    try:
        listing_id = ((event or {}).get("pathParameters") or {}).get("id")
        if listing_id:
            return _detail(listing_id)
        return _list((event or {}).get("queryStringParameters") or {})
    except PydanticValidationError as err:
        return _response(400, {"error": _format_validation_error(err)})
    except ValidationError as err:
        return _response(400, {"error": str(err)})
    except Exception as err:  # noqa: BLE001 — catch-all mirrors signup/me
        return _response(500, {"error": str(err)})

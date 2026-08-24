"""Staff-only admin listings API (todo.md Steps 32-35) — one function, four routes:

  POST   /admin/listings              create a listing (public fields + internal_* sourcing)
  PUT    /admin/listings/{id}         patch public fields and/or internal_* sourcing fields
  DELETE /admin/listings/{id}         soft delete (status -> ARCHIVED, never a hard erase)
  POST   /admin/listings/{id}/media   presigned S3 PUT url; the key is attached immediately

AUCTION/SOURCING VOCABULARY IS ALLOWED HERE BY DESIGN — this is the internal
staff API (AGENTS.md rule 3), never wired to a public route. The public surface
stays clean via db.serialize.to_public + the Step 31 leakage contract test.

Auth: JwtAuth at the gateway (template; the authorizer requires the staff group
for /admin/*) AND require_staff in the handler — sam local does not invoke Lambda
authorizers, so the handler is what the local loop actually exercises.

Media (Step 35): browsers PUT files straight to S3 via a short-lived SigV4
presigned URL — no binary through the 6MB Lambda payload. The key is attached at
issuance time; an abandoned upload only leaves a dead key (harmless: presigned
GETs 404, the staff UI can prune). Presigned PUTs are authorized against the
SIGNER's permissions — hence the function's s3:PutObject policy in the template.
"""

import decimal
import importlib.util
import json
import os
import re
from datetime import datetime, timezone
from pathlib import Path

import boto3
from botocore.config import Config
from pydantic import ValidationError as PydanticValidationError

from auth.tokens import AuthError, claims_from_event, require_staff
from db import listings, sourcing
from db.client import create_resource
from db.errors import NotFoundError, ValidationError
from db.serialize import STORAGE_KEYS

# Colocated pydantic contracts, loaded under a UNIQUE module name — resolves both
# in Lambda (flat /var/task) and under pytest's importlib-mode sibling loads
# (functions share the models.py basename, so a bare `import models` would collide).
_MODELS_SPEC = importlib.util.spec_from_file_location(
    "keicarhub_admin_listings_models", str(Path(__file__).resolve().parent / "models.py")
)
models = importlib.util.module_from_spec(_MODELS_SPEC)
_MODELS_SPEC.loader.exec_module(models)

URL_EXPIRY_SECONDS = 900  # 15 min — enough for a staffer on a slow connection, short enough to limit exposure


class _JsonEncoder(json.JSONEncoder):
    """Belt-and-braces over model_dump(mode="json"): any Decimal reaching the
    encoder via an extra (undeclared) field still serializes as a JSON number."""

    def default(self, o):
        if isinstance(o, decimal.Decimal):
            return int(o) if o == o.to_integral_value() else float(o)
        return super().default(o)


def _format_validation_error(err):
    # "field: message; field: message" — keeps the field names in 400 bodies,
    # matching the tested contract.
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


def _parse_body(event):
    raw = (event or {}).get("body")
    if raw is None:
        return {}
    if isinstance(raw, (bytes, bytearray)):
        raw = raw.decode("utf-8", "replace")
    try:
        parsed = json.loads(raw)
    except ValueError as err:
        raise ValidationError(f"request body must be valid JSON: {err}") from err
    if not isinstance(parsed, dict):
        raise ValidationError("request body must be a JSON object")
    return parsed


def _staff_view(item):
    # full item minus DynamoDB storage keys — internals stay IN (this is the
    # staff view; the public serializer is db.serialize.to_public)
    stripped = {
        k: v
        for k, v in item.items()
        if k not in STORAGE_KEYS and not k.startswith("gsi")
    }
    return models.AdminListing.model_validate(stripped).model_dump(mode="json")


def _require_listing(table, listing_id):
    item = listings.get_listing(table, listing_id, include_internal=True)
    if item is None:
        raise NotFoundError(f"listing {listing_id} not found")
    return item


def _create(event):
    request = models.AdminListingCreate.model_validate(_parse_body(event))
    item = listings.create_listing(_table(), request.model_dump())
    return _response(201, _staff_view(item))


def _update(listing_id, event):
    request = models.AdminListingUpdate.model_validate(_parse_body(event))
    patch = request.model_dump(exclude_unset=True)
    # Ownership split (docs/data-model.md §3): public fields -> db.listings,
    # internal_* -> db.sourcing. Each layer refuses the other half, so the
    # handler's only job is routing by prefix.
    public_patch = {k: v for k, v in patch.items() if not k.startswith("internal_")}
    internal_patch = {k: v for k, v in patch.items() if k.startswith("internal_")}
    table = _table()
    if public_patch:
        listings.update_listing(table, listing_id, public_patch)
    if internal_patch:
        sourcing.update_sourcing(table, listing_id, internal_patch)
    return _response(200, _staff_view(_require_listing(table, listing_id)))


def _archive(listing_id):
    return _response(200, _staff_view(listings.archive_listing(_table(), listing_id)))


def _safe_name(filename):
    # keep it filesystem- and URL-boring: alnum, dot, dash, underscore only
    name = os.path.basename((filename or "").replace("\\", "/"))
    cleaned = re.sub(r"[^A-Za-z0-9._-]+", "-", name).strip("-.")
    return (cleaned or "upload")[:80]


def _object_key(listing_id, request):
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    suffix = models.MEDIA_CONTENT_TYPES[request.content_type]
    if request.kind == "condition_report":
        return f"{listing_id}/condition-report-{stamp}{suffix}"
    return f"{listing_id}/photo-{stamp}-{_safe_name(request.filename)}"


def _media_upload(listing_id, event):
    request = models.MediaUploadRequest.model_validate(_parse_body(event))
    key = _object_key(listing_id, request)
    url = _s3_client().generate_presigned_url(
        "put_object",
        Params={
            "Bucket": os.environ["MEDIA_BUCKET"],
            "Key": key,
            "ContentType": request.content_type,
        },
        ExpiresIn=URL_EXPIRY_SECONDS,
    )
    table = _table()
    item = _require_listing(table, listing_id)  # unknown listing -> 404 before a URL is handed out
    if request.kind == "photo":
        photos = list(item.get("photos") or []) + [key]
        listings.update_listing(table, listing_id, {"photos": photos})
    else:
        listings.update_listing(table, listing_id, {"condition_report_image": key})
    payload = models.MediaUploadResponse.model_validate(
        {"key": key, "upload_url": url, "expires_in": URL_EXPIRY_SECONDS}
    )
    return _response(201, payload.model_dump(mode="json"))


def handler(event, context):
    try:
        try:
            claims = claims_from_event(event)
        except AuthError as err:
            return _response(err.status_code, {"error": str(err)})
        try:
            require_staff(claims)
        except AuthError as err:
            return _response(err.status_code, {"error": str(err)})

        method = (
            ((event or {}).get("requestContext") or {}).get("http", {}).get("method")
            or (event or {}).get("httpMethod")
        )
        listing_id = ((event or {}).get("pathParameters") or {}).get("id")
        if method == "POST":
            # POST /admin/listings (create) vs POST /admin/listings/{id}/media (upload)
            return _media_upload(listing_id, event) if listing_id else _create(event)
        if method in ("PUT", "DELETE"):
            if not listing_id:
                return _response(400, {"error": "listing id is required"})
            return _update(listing_id, event) if method == "PUT" else _archive(listing_id)
        return _response(405, {"error": f"method {method} not allowed"})
    except PydanticValidationError as err:
        return _response(400, {"error": _format_validation_error(err)})
    except NotFoundError as err:
        return _response(404, {"error": str(err)})
    except ValidationError as err:
        return _response(400, {"error": str(err)})
    except Exception as err:  # noqa: BLE001 — catch-all mirrors signup/me
        return _response(500, {"error": str(err)})


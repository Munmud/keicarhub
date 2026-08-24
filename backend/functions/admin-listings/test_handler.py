"""TDD red-first (todo.md Steps 32-37 — staff-only admin listings API).

Auth model: JwtAuth at the gateway (template, Step 36) AND require_staff in the
handler — sam local does not invoke Lambda authorizers, so handler-level
enforcement is what the local loop actually exercises (same as /auth/me).

Auction/sourcing vocabulary is EXPECTED in this module's requests/responses —
this is the internal API (AGENTS.md rule 3). The public surface stays clean via
db.serialize.to_public + functions/public-listings/test_no_auction_leakage.py.
"""

import importlib.util
import json
import urllib.request
from pathlib import Path

import boto3
import pytest
from botocore.config import Config
from botocore.exceptions import ClientError

import db.listings as listings

from auth import tokens

_SPEC = importlib.util.spec_from_file_location(
    "admin_listings_handler", str(Path(__file__).resolve().parent / "handler.py")
)
admin = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(admin)

ISSUER = "https://cognito-idp.ap-northeast-1.amazonaws.com/local-mock-pool"
AUDIENCE = "local-client"
SECRET = "unit-test-secret-0123456789-0123456789"

MEDIA_BUCKET = "keicarhub-test-func-media"
LOCALSTACK = "http://localhost:4566"


def staff_token(sub="admin-sub-1"):
    return tokens.issue_token(sub, "admin@keicarhub.local", ["staff"], issuer=ISSUER, audience=AUDIENCE, secret=SECRET)


def customer_token():
    return tokens.issue_token("cust-sub-1", "cust@example.jp", ["customers"], issuer=ISSUER, audience=AUDIENCE, secret=SECRET)


def auth_event(method, token=None, body=None, listing_id=None, path=None):
    event = {"requestContext": {"http": {"method": method}}, "headers": {}}
    if token:
        event["headers"]["Authorization"] = f"Bearer {token}"
    if body is not None:
        event["body"] = json.dumps(body)
    if listing_id:
        event["pathParameters"] = {"id": listing_id}
    if path:
        event["rawPath"] = path
    return event


def call(event):
    return admin.handler(event, None)


def body_of(res):
    return json.loads(res["body"])


def create_valid():
    res = call(auth_event("POST", staff_token(), body=dict(VALID_CREATE)))
    assert res["statusCode"] == 201, res["body"]
    return body_of(res)["listing_id"]


VALID_CREATE = {
    "model": "Daihatsu Mira",
    "listing_type": "PRE_ORDER",
    "estimated_total_price_yen": 124202,
    "mileage_km": 165803,
    "year": "2012-02",
    "internal_auction_site": "AUCNET Kyoyuzaiko",
    "internal_lot_no": "78711",
    "internal_target_bid_yen": 55000,
    "internal_sourcing_notes": "Sasadori direct-assessment program",
}


@pytest.fixture(autouse=True)
def _env(db_env, func_table):
    return None


# --- Step 32: POST /admin/listings ------------------------------------------------


def test_create_requires_a_token():
    res = call(auth_event("POST", body=VALID_CREATE))
    assert res["statusCode"] == 401
    assert "token" in body_of(res)["error"]


def test_create_rejects_a_customer_token():
    res = call(auth_event("POST", customer_token(), body=VALID_CREATE))
    assert res["statusCode"] == 403
    assert "staff" in body_of(res)["error"]


def test_create_makes_a_listing_with_internal_sourcing_fields(func_table):
    res = call(auth_event("POST", staff_token(), body=VALID_CREATE))
    assert res["statusCode"] == 201
    data = body_of(res)
    assert data["model"] == "Daihatsu Mira"
    assert data["vehicle_class"] == "KEI"  # derived from the model, never supplied
    assert data["status"] == "ACTIVE"
    # internal fields are PRESENT here — this is the staff view
    assert data["internal_auction_site"] == "AUCNET Kyoyuzaiko"
    assert data["internal_lot_no"] == "78711"
    assert data["internal_target_bid_yen"] == 55000
    assert data["internal_sourcing_notes"].startswith("Sasadori")

    row = listings.get_listing(func_table, data["listing_id"], include_internal=True)
    assert row["internal_sourcing_status"] == "SOURCING_IN_PROGRESS"  # default queue
    assert row["vehicle_class"] == "KEI"


def test_create_rejects_an_unknown_model():
    res = call(auth_event("POST", staff_token(), body={**VALID_CREATE, "model": "Toyota Corolla"}))
    assert res["statusCode"] == 400
    assert "catalog" in body_of(res)["error"]


def test_create_rejects_a_bad_listing_type():
    res = call(auth_event("POST", staff_token(), body={**VALID_CREATE, "listing_type": "AUCTION"}))
    assert res["statusCode"] == 400
    assert "listing_type" in body_of(res)["error"]


def test_create_rejects_a_missing_required_field():
    body = {k: v for k, v in VALID_CREATE.items() if k != "estimated_total_price_yen"}
    res = call(auth_event("POST", staff_token(), body=body))
    assert res["statusCode"] == 400
    assert "estimated_total_price_yen" in body_of(res)["error"]


def test_create_rejects_an_unknown_internal_field():
    res = call(auth_event("POST", staff_token(), body={**VALID_CREATE, "internal_secret": "nope"}))
    assert res["statusCode"] == 400
    assert "internal_secret" in body_of(res)["error"]


def test_create_rejects_a_malformed_json_body():
    res = admin.handler(
        {"requestContext": {"http": {"method": "POST"}}, "headers": {"Authorization": f"Bearer {staff_token()}"},
         "body": "{not-json"},
        None,
    )
    assert res["statusCode"] == 400


# --- Step 33: PUT /admin/listings/{id} --------------------------------------------


def test_update_patches_public_and_internal_fields(func_table):
    listing_id = create_valid()
    res = call(auth_event("PUT", staff_token(), listing_id=listing_id, body={
        "mileage_km": 169000,
        "internal_target_bid_yen": 60000,
        "internal_sourcing_notes": "re-assessed 2026-08-24",
    }))
    assert res["statusCode"] == 200, res["body"]
    data = body_of(res)
    assert data["mileage_km"] == 169000
    assert data["internal_target_bid_yen"] == 60000
    assert data["internal_sourcing_notes"] == "re-assessed 2026-08-24"
    # untouched fields survive
    assert data["internal_auction_site"] == "AUCNET Kyoyuzaiko"

    row = listings.get_listing(func_table, listing_id, include_internal=True)
    assert row["mileage_km"] == 169000


def test_update_of_an_unknown_listing_id_is_a_404():
    res = call(auth_event("PUT", staff_token(), listing_id="listing#missing", body={"mileage_km": 1}))
    assert res["statusCode"] == 404
    assert "not found" in body_of(res)["error"]


def test_update_rejects_a_direct_internal_sourcing_status_patch(func_table):
    # sourcing status moves only through its dedicated transition helper (Step 18);
    # a free-form status write would bypass WON/LOST gating
    listing_id = create_valid()
    res = call(auth_event("PUT", staff_token(), listing_id=listing_id, body={"internal_sourcing_status": "WON"}))
    assert res["statusCode"] == 400
    assert "internal_sourcing_status" in body_of(res)["error"]


def test_update_rejects_a_customer_token(func_table):
    listing_id = create_valid()
    res = call(auth_event("PUT", customer_token(), listing_id=listing_id, body={"mileage_km": 1}))
    assert res["statusCode"] == 403


# --- Step 34: DELETE /admin/listings/{id} (soft delete) ---------------------------


def test_archive_soft_deletes_the_listing(func_table):
    listing_id = create_valid()
    res = call(auth_event("DELETE", staff_token(), listing_id=listing_id))
    assert res["statusCode"] == 200, res["body"]
    assert body_of(res)["status"] == "ARCHIVED"

    # soft delete: still readable internally, hidden from the public DETAIL view
    row = listings.get_listing(func_table, listing_id, include_internal=True)
    assert row["status"] == "ARCHIVED"
    # the public view of the same item stays internal-free (rule 3 — archiving is
    # not a leak vector); the public handler 404s ARCHIVED on detail (its own tests)
    public = listings.get_listing(func_table, listing_id)
    assert public["status"] == "ARCHIVED"
    assert not [k for k in public if k.startswith("internal_")]


def test_archive_of_an_unknown_listing_id_is_a_404():
    res = call(auth_event("DELETE", staff_token(), listing_id="listing#missing"))
    assert res["statusCode"] == 404


# --- Step 35: POST /admin/listings/{id}/media -------------------------------------


@pytest.fixture()
def media_env(db_env, monkeypatch):
    monkeypatch.setenv("S3_ENDPOINT", LOCALSTACK)
    monkeypatch.setenv("MEDIA_BUCKET", MEDIA_BUCKET)


@pytest.fixture(scope="module")
def media_bucket():
    client = boto3.client(
        "s3",
        endpoint_url=LOCALSTACK,
        region_name="ap-northeast-1",
        aws_access_key_id="test",
        aws_secret_access_key="test",
        config=Config(signature_version="s3v4"),
    )
    try:
        client.head_bucket(Bucket=MEDIA_BUCKET)
    except ClientError as err:
        if err.response["Error"]["Code"] not in ("404", "NoSuchBucket", "NotFound"):
            pytest.fail(f"LocalStack not reachable at {LOCALSTACK} — run 'docker compose up -d' first. ({err})")
        client.create_bucket(
            Bucket=MEDIA_BUCKET,
            CreateBucketConfiguration={"LocationConstraint": "ap-northeast-1"},
        )
    return client


def test_media_photo_upload_issues_a_working_presigned_put(func_table, media_bucket, media_env):
    listing_id = create_valid()
    res = call(auth_event(
        "POST", staff_token(),
        body={"kind": "photo", "filename": "front (1).jpg", "content_type": "image/jpeg"},
        listing_id=listing_id,
        path=f"/admin/listings/{listing_id}/media",
    ))
    assert res["statusCode"] == 201, res["body"]
    data = body_of(res)
    assert data["key"].startswith(f"{listing_id}/photo-")
    assert ".jpg" in data["key"]
    assert data["expires_in"] == 900

    # the presigned PUT actually works against LocalStack
    req = urllib.request.Request(data["upload_url"], data=b"\xff\xd8\xff\xe0fake-jpeg", method="PUT")
    req.add_header("content-type", "image/jpeg")
    with urllib.request.urlopen(req, timeout=10) as put_res:
        assert put_res.status in (200, 201)
    media_bucket.head_object(Bucket=MEDIA_BUCKET, Key=data["key"])

    # and the key is attached to the listing
    row = listings.get_listing(func_table, listing_id, include_internal=True)
    assert data["key"] in row["photos"]


def test_media_condition_report_upload_sets_the_field(func_table, media_env):
    # presigning is offline — no LocalStack needed for this path
    listing_id = create_valid()
    res = call(auth_event(
        "POST", staff_token(),
        body={"kind": "condition_report", "filename": "report.pdf", "content_type": "application/pdf"},
        listing_id=listing_id,
        path=f"/admin/listings/{listing_id}/media",
    ))
    assert res["statusCode"] == 201, res["body"]
    data = body_of(res)
    assert data["key"].startswith(f"{listing_id}/condition-report-")
    assert data["key"].endswith(".pdf")

    row = listings.get_listing(func_table, listing_id, include_internal=True)
    assert row["condition_report_image"] == data["key"]


def test_media_photo_upload_requires_a_filename(func_table, media_env):
    listing_id = create_valid()
    res = call(auth_event(
        "POST", staff_token(),
        body={"kind": "photo", "content_type": "image/jpeg"},
        listing_id=listing_id,
        path=f"/admin/listings/{listing_id}/media",
    ))
    assert res["statusCode"] == 400
    assert "filename" in body_of(res)["error"]


def test_media_upload_rejects_an_unsupported_content_type(func_table, media_env):
    listing_id = create_valid()
    res = call(auth_event(
        "POST", staff_token(),
        body={"kind": "photo", "filename": "x.html", "content_type": "text/html"},
        listing_id=listing_id,
        path=f"/admin/listings/{listing_id}/media",
    ))
    assert res["statusCode"] == 400
    assert "content_type" in body_of(res)["error"]


def test_media_upload_rejects_a_customer_token(func_table, media_env):
    listing_id = create_valid()
    res = call(auth_event(
        "POST", customer_token(),
        body={"kind": "photo", "filename": "x.jpg", "content_type": "image/jpeg"},
        listing_id=listing_id,
        path=f"/admin/listings/{listing_id}/media",
    ))
    assert res["statusCode"] == 403


def test_media_upload_of_an_unknown_listing_id_is_a_404(func_table, media_env):
    res = call(auth_event(
        "POST", staff_token(),
        body={"kind": "photo", "filename": "x.jpg", "content_type": "image/jpeg"},
        listing_id="listing#missing",
        path="/admin/listings/listing%23missing/media",
    ))
    assert res["statusCode"] == 404



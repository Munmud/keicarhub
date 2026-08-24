"""TDD red-first (todo.md Steps 27-30 — GET /listings, GET /listings/{id}).

Contract:
- GET /listings: unfiltered = BOTH listing types merged, newest first; ?type=
  IN_STOCK|PRE_ORDER filters; ?model=<canonical name> filters (gsi2); ?type+?model
  combine; ARCHIVED never appears; ?limit caps at the newest N.
- GET /listings/{id}: full public shape; photos/condition_report_image object keys
  resolved to presigned S3 GET URLs (offline presigning — LocalStack not required
  for these tests); 404 for unknown id AND for ARCHIVED.
- 400 with a catalog-citing message for an unknown model; 400 for bad type/limit.

Runs against the disposable keicarhub-test-func-main table (functions/conftest.py).
Tests seed listings with created_at in 2030 so membership/ordering assertions stay
deterministic on the session-shared table.
"""

import importlib.util
import json
from pathlib import Path

import pytest

import db.listings as listings

_SPEC = importlib.util.spec_from_file_location(
    "public_listings_handler", str(Path(__file__).resolve().parent / "handler.py")
)
api = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(api)

BUCKET = "keicarhub-test-func-media"
S3_LOCAL = "http://localhost:4566"


def call(event):
    return api.handler(event, None)


def body_of(res):
    return json.loads(res["body"])


@pytest.fixture(autouse=True)
def _env(db_env, func_table, monkeypatch):
    monkeypatch.setenv("MEDIA_BUCKET", BUCKET)
    monkeypatch.setenv("S3_ENDPOINT", S3_LOCAL)


def seed(func_table, listing_id, listing_type="PRE_ORDER", created_at="2030-01-01T00:00:00.000Z", **extra):
    return listings.create_listing(
        func_table,
        {
            "listing_id": listing_id,
            "model": "Daihatsu Mira Cocoa",
            "listing_type": listing_type,
            "estimated_total_price_yen": 124202,
            "photos": [f"{listing_id}/photo-1.jpg", f"{listing_id}/photo-2.jpg"],
            "condition_report_image": f"{listing_id}/condition-report.jpg",
            "created_at": created_at,
            **extra,
        },
    )


# --- GET /listings --------------------------------------------------------------


def test_list_merges_both_types_newest_first(func_table):
    seed(func_table, "l-merge-1", listing_type="IN_STOCK", created_at="2030-01-01T00:00:00.000Z")
    seed(func_table, "l-merge-2", listing_type="PRE_ORDER", created_at="2030-01-02T00:00:00.000Z")
    seed(func_table, "l-merge-3", listing_type="PRE_ORDER", created_at="2030-01-03T00:00:00.000Z")

    res = call({"queryStringParameters": {}})
    assert res["statusCode"] == 200
    data = body_of(res)
    ids = [i["listing_id"] for i in data["items"]]
    assert data["count"] == len(data["items"])
    assert set(ids) >= {"l-merge-1", "l-merge-2", "l-merge-3"}  # shared table — at least ours
    assert ids.index("l-merge-3") < ids.index("l-merge-2") < ids.index("l-merge-1")  # newest first


def test_list_filters_by_type(func_table):
    seed(func_table, "l-type-in", listing_type="IN_STOCK", created_at="2030-01-05T00:00:00.000Z")
    seed(func_table, "l-type-pre", listing_type="PRE_ORDER", created_at="2030-01-06T00:00:00.000Z")

    res = call({"queryStringParameters": {"type": "IN_STOCK"}})
    assert res["statusCode"] == 200
    ids = [i["listing_id"] for i in body_of(res)["items"]]
    assert "l-type-in" in ids
    assert "l-type-pre" not in ids
    assert all(i["listing_type"] == "IN_STOCK" for i in body_of(res)["items"])


def test_list_filters_by_model(func_table):
    seed(func_table, "l-model-cocoa", created_at="2030-01-07T00:00:00.000Z")
    seed(func_table, "l-model-tanto", model="Daihatsu Tanto", created_at="2030-01-08T00:00:00.000Z")

    res = call({"queryStringParameters": {"model": "Daihatsu Tanto"}})
    assert res["statusCode"] == 200
    ids = [i["listing_id"] for i in body_of(res)["items"]]
    assert "l-model-tanto" in ids
    assert "l-model-cocoa" not in ids
    assert all(i["model"] == "Daihatsu Tanto" for i in body_of(res)["items"])


def test_list_combines_model_and_type_filters(func_table):
    seed(func_table, "l-combo-in", model="Daihatsu Wake", listing_type="IN_STOCK", created_at="2030-01-09T00:00:00.000Z")
    seed(func_table, "l-combo-pre", model="Daihatsu Wake", listing_type="PRE_ORDER", created_at="2030-01-10T00:00:00.000Z")

    res = call({"queryStringParameters": {"model": "Daihatsu Wake", "type": "IN_STOCK"}})
    assert res["statusCode"] == 200
    ids = [i["listing_id"] for i in body_of(res)["items"]]
    assert "l-combo-in" in ids
    assert "l-combo-pre" not in ids


def test_list_excludes_archived(func_table):
    seed(func_table, "l-gone", created_at="2030-01-11T00:00:00.000Z")
    listings.archive_listing(func_table, "l-gone")

    res = call({"queryStringParameters": {}})
    assert res["statusCode"] == 200
    ids = [i["listing_id"] for i in body_of(res)["items"]]
    assert "l-gone" not in ids


def test_list_limit_returns_the_newest_n(func_table):
    seed(func_table, "l-cap-1", created_at="2030-01-12T00:00:00.000Z")
    seed(func_table, "l-cap-2", created_at="2030-01-13T00:00:00.000Z")
    seed(func_table, "l-cap-3", created_at="2030-01-14T00:00:00.000Z")

    res = call({"queryStringParameters": {"limit": "2"}})
    assert res["statusCode"] == 200
    data = body_of(res)
    assert data["count"] == 2
    ids = [i["listing_id"] for i in data["items"]]
    assert "l-cap-3" in ids and "l-cap-2" in ids and "l-cap-1" not in ids  # ours dominate 2030 dates


def test_list_for_a_model_with_no_listings_returns_empty(func_table):
    res = call({"queryStringParameters": {"model": "Daihatsu Copen"}})
    assert res["statusCode"] == 200
    data = body_of(res)
    assert data["count"] == 0 and data["items"] == []


def test_list_rejects_an_unknown_listing_type(func_table):
    res = call({"queryStringParameters": {"type": "AUCTION"}})
    assert res["statusCode"] == 400
    assert "listing_type" in body_of(res)["error"]


def test_list_rejects_a_model_outside_the_catalog(func_table):
    res = call({"queryStringParameters": {"model": "Toyota Corolla"}})
    assert res["statusCode"] == 400
    assert "catalog" in body_of(res)["error"]


def test_list_rejects_a_non_integer_limit(func_table):
    res = call({"queryStringParameters": {"limit": "many"}})
    assert res["statusCode"] == 400
    assert "limit" in body_of(res)["error"]


# --- GET /listings/{id} ---------------------------------------------------------


def test_detail_returns_the_full_public_shape_with_resolved_image_urls(func_table):
    seed(func_table, "l-detail-1")

    res = call({"pathParameters": {"id": "l-detail-1"}})
    assert res["statusCode"] == 200
    item = body_of(res)
    assert item["listing_id"] == "l-detail-1"
    assert item["model"] == "Daihatsu Mira Cocoa"
    assert item["vehicle_class"] == "KEI"  # derived field is public
    assert item["estimated_total_price_yen"] == 124202
    assert len(item["photos"]) == 2
    for url, key in zip(item["photos"], ["l-detail-1/photo-1.jpg", "l-detail-1/photo-2.jpg"]):
        assert url.startswith(f"{S3_LOCAL}/{BUCKET}/")
        assert key.split("/")[-1] in url  # boto3 may percent-encode the slash
        assert "X-Amz-Signature" in url  # presigned, not a bare key
    assert "X-Amz-Signature" in item["condition_report_image"]


def test_detail_keeps_keys_unresolved_when_a_listing_has_no_images(func_table):
    seed(func_table, "l-detail-2", photos=None, condition_report_image=None)

    res = call({"pathParameters": {"id": "l-detail-2"}})
    assert res["statusCode"] == 200
    item = body_of(res)
    assert item.get("photos") is None and item.get("condition_report_image") is None


def test_detail_for_an_unknown_id_is_404(func_table):
    res = call({"pathParameters": {"id": "does-not-exist"}})
    assert res["statusCode"] == 404


def test_detail_for_an_archived_listing_is_404(func_table):
    seed(func_table, "l-detail-arch", created_at="2030-01-15T00:00:00.000Z")
    listings.archive_listing(func_table, "l-detail-arch")

    res = call({"pathParameters": {"id": "l-detail-arch"}})
    assert res["statusCode"] == 404


def test_urls_fall_back_to_real_s3_when_no_endpoint_override(func_table, monkeypatch):
    monkeypatch.setenv("S3_ENDPOINT", "")  # '' (prod) means no override
    seed(func_table, "l-detail-3", created_at="2030-01-16T00:00:00.000Z")

    res = call({"pathParameters": {"id": "l-detail-3"}})
    assert res["statusCode"] == 200
    assert body_of(res)["photos"][0].startswith(f"https://{BUCKET}.s3.")

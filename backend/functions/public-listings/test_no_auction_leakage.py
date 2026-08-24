"""TDD red-first (todo.md Step 31 — the "no auction leakage" CONTRACT test).

Asserts, at the endpoint level, that no public listings response ever contains:
- the literal word "auction" (or any sourcing term: lot, bid, sourcing, won/lost)
- any internal_* attribute
- any seeded internal VALUE (auction site name, lot number, target bid amount)
- any storage key (pk/sk/gsi*)

Term checks run on the raw JSON body; value checks walk the parsed structure
(presigned URLs contain hex/digits that could false-positive a raw substring
check on numeric values). Complements db-layer test_serialize.py, which pins the
serializer this endpoint rides on.
"""

import importlib.util
import json
from pathlib import Path

import pytest

import db.listings as listings
import db.sourcing as sourcing

_SPEC = importlib.util.spec_from_file_location(
    "public_listings_handler_leak", str(Path(__file__).resolve().parent / "handler.py")
)
api = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(api)

BUCKET = "keicarhub-test-func-media"

# Terms that must never appear in a public response body (raw-substring safe:
# none can occur inside presigned-URL hex/alphanumerics).
FORBIDDEN_TERMS = ["auction", "internal_", "sourcing", "aucnet", "kyoyuzaiko", "lot", "bid"]

LEAKY_ID = "l-leaky"
LEAKY_VALUES = ["AUCNET Kyoyuzaiko", "78711", 60000, "2026-09-14T23:59"]


def body_of(res):
    return json.loads(res["body"])


def all_values(node):
    if isinstance(node, dict):
        for value in node.values():
            yield from all_values(value)
    elif isinstance(node, list):
        for value in node:
            yield from all_values(value)
    else:
        yield node


@pytest.fixture(autouse=True)
def _env(db_env, func_table, monkeypatch):
    monkeypatch.setenv("MEDIA_BUCKET", BUCKET)
    monkeypatch.setenv("S3_ENDPOINT", "http://localhost:4566")


@pytest.fixture(scope="module")
def leaky_listing(func_table):
    listings.create_listing(
        func_table,
        {
            "listing_id": LEAKY_ID,
            "model": "Daihatsu Tanto",
            "listing_type": "PRE_ORDER",
            "estimated_total_price_yen": 999999,
            "photos": [f"{LEAKY_ID}/photo-1.jpg"],
            "created_at": "2031-01-01T00:00:00.000Z",
        },
    )
    sourcing.update_sourcing(
        func_table,
        LEAKY_ID,
        {
            "internal_auction_site": "AUCNET Kyoyuzaiko",
            "internal_lot_no": "78711",
            "internal_target_bid_yen": 60000,
            "internal_negotiation_deadline": "2026-09-14T23:59",
            "internal_sourcing_notes": "auction sheet checked; bid planned at the auction",
        },
    )
    return LEAKY_ID


def test_list_response_contains_no_auction_terms_or_values(func_table, leaky_listing):
    res = api.handler({"queryStringParameters": {"type": "PRE_ORDER"}}, None)
    assert res["statusCode"] == 200
    raw = res["body"].lower()
    for term in FORBIDDEN_TERMS:
        assert term not in raw, f"forbidden term '{term}' leaked into GET /listings"
    values = list(all_values(body_of(res)))
    for value in LEAKY_VALUES:
        assert value not in values, f"internal value {value!r} leaked into GET /listings"


def test_detail_response_contains_no_auction_terms_or_values(func_table, leaky_listing):
    res = api.handler({"pathParameters": {"id": LEAKY_ID}}, None)
    assert res["statusCode"] == 200
    raw = res["body"].lower()
    for term in FORBIDDEN_TERMS:
        assert term not in raw, f"forbidden term '{term}' leaked into GET /listings/{{id}}"
    values = list(all_values(body_of(res)))
    for value in LEAKY_VALUES:
        assert value not in values, f"internal value {value!r} leaked into GET /listings/{{id}}"


def test_either_response_has_no_storage_or_internal_keys(func_table, leaky_listing):
    for res in (
        api.handler({"queryStringParameters": {}}, None),
        api.handler({"pathParameters": {"id": LEAKY_ID}}, None),
    ):
        assert res["statusCode"] == 200
        for value in all_values(body_of(res)):
            if isinstance(value, dict):
                for key in value:
                    assert not key.startswith("internal_")
                    assert not key.startswith("gsi") and key not in ("pk", "sk")


def test_the_public_handler_never_imports_the_sourcing_module():
    # Containment guard (Step 19): only db.listings/db.catalog data paths are
    # allowed on public routes — db.sourcing is the internal-only module.
    source = (Path(__file__).resolve().parent / "handler.py").read_text(encoding="utf-8")
    assert "db.sourcing" not in source and "from db import sourcing" not in source

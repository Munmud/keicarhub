"""The serializer is what todo.md Step 31's "no auction leakage" contract rides on."""

import pytest

from db.errors import InternalLeakError
from db.serialize import assert_no_internal_leak, strip_internal, to_public

ITEM = {
    "pk": "LISTING#l1",
    "sk": "METADATA",
    "listing_id": "l1",
    "model": "Daihatsu Mira Cocoa",
    "status": "ACTIVE",
    "internal_auction_site": "AUCNET Kyoyuzaiko",
    "internal_lot_no": "78711",
    "internal_target_bid_yen": 60000,
    "gsi1pk": "LISTINGTYPE#PRE_ORDER",
    "gsi1sk": "STATUS#ACTIVE#CREATED#2026-08-23T09:00:00Z",
}


def test_strip_internal_removes_every_internal_key_and_keeps_the_rest():
    out = strip_internal(ITEM)
    assert [k for k in out if k.startswith("internal_")] == []
    assert out["pk"] == "LISTING#l1"  # storage keys kept — strip_internal is for admin paths
    assert out["model"] == "Daihatsu Mira Cocoa"


def test_to_public_removes_internal_and_storage_keys():
    out = to_public(ITEM)
    assert sorted(out) == ["listing_id", "model", "status"]


def test_to_public_handles_none_input():
    assert to_public(None) is None


def test_assert_no_internal_leak_raises_on_a_nested_internal_field():
    with pytest.raises(InternalLeakError, match=r"internal field leaked into GET /listings"):
        assert_no_internal_leak(
            {"body": {"listing": {"internal_lot_no": "78711"}}}, "GET /listings"
        )


def test_assert_no_internal_leak_passes_clean_payloads():
    assert_no_internal_leak({"body": {"listing": {"model": "Tanto", "photos": ["p1"]}}})

"""Internal sourcing-field helpers (todo.md Step 19) — the ONLY module that reads or
writes auction/sourcing internals. Kept separate so proving they never reach public
code paths (todo.md Step 31/74) is a matter of inspecting imports, not hunting calls."""

import pytest

from db import listings, sourcing
from db.errors import NotFoundError, ValidationError


def seed_listing(table, listing_id):
    return listings.create_listing(
        table,
        {
            "listing_id": listing_id,
            "model": "Daihatsu Mira Cocoa",
            "listing_type": "PRE_ORDER",
            "estimated_total_price_yen": 124202,
            "internal_auction_site": "AUCNET Kyoyuzaiko",
            "internal_lot_no": "78711",
            "internal_negotiation_deadline": "2026-09-14T23:59",
            "internal_target_bid_yen": 60000,
            "internal_sourcing_notes": "check panels",
        },
    )


def test_get_sourcing_returns_only_listing_id_and_internal_fields(table):
    seed_listing(table, "l-s1")
    view = sourcing.get_sourcing(table, "l-s1")
    assert view["listing_id"] == "l-s1"
    assert view["internal_auction_site"] == "AUCNET Kyoyuzaiko"
    assert view["internal_lot_no"] == "78711"
    assert view["internal_target_bid_yen"] == 60000
    assert [k for k in view if not k.startswith("internal_") and k != "listing_id"] == []


def test_get_sourcing_returns_none_for_unknown_listings(table):
    assert sourcing.get_sourcing(table, "ghost") is None


def test_update_sourcing_patches_sourcing_fields_only(table):
    seed_listing(table, "l-s2")
    updated = sourcing.update_sourcing(
        table,
        "l-s2",
        {
            "internal_target_bid_yen": 62000,
            "internal_sourcing_notes": "raised ceiling after inspection",
            "internal_vehicle_location": "Shizuoka / Hamamatsu-shi",
        },
    )
    assert updated["internal_target_bid_yen"] == 62000
    assert updated["internal_sourcing_notes"] == "raised ceiling after inspection"
    assert updated["internal_auction_site"] == "AUCNET Kyoyuzaiko"  # untouched fields survive


def test_update_sourcing_refuses_public_fields_and_internal_sourcing_status(table):
    seed_listing(table, "l-s3")
    with pytest.raises(ValidationError, match="internal_"):
        sourcing.update_sourcing(table, "l-s3", {"model": "Daihatsu Tanto"})
    with pytest.raises(ValidationError, match="update_sourcing_status"):
        sourcing.update_sourcing(table, "l-s3", {"internal_sourcing_status": "WON"})
    with pytest.raises(NotFoundError, match="not found"):
        sourcing.update_sourcing(table, "ghost", {"internal_lot_no": "1"})


def test_update_sourcing_status_validates_enum_and_moves_between_queues(table):
    seed_listing(table, "l-s4")
    updated = sourcing.update_sourcing_status(table, "l-s4", "WON")
    assert updated["internal_sourcing_status"] == "WON"
    assert updated["gsi3pk"] == "SOURCINGSTATUS#WON"

    won_queue = sourcing.list_listings_by_sourcing_status(table, "WON")
    assert "l-s4" in [r["listing_id"] for r in won_queue]
    in_progress = sourcing.list_listings_by_sourcing_status(table, "SOURCING_IN_PROGRESS")
    assert all(r["listing_id"] != "l-s4" for r in in_progress)

    with pytest.raises(ValidationError, match="SOURCING_IN_PROGRESS"):
        sourcing.update_sourcing_status(table, "l-s4", "MAYBE")


def test_staff_queue_view_includes_internal_fields_staff_only_by_construction(table):
    seed_listing(table, "l-s5")
    queue = sourcing.list_listings_by_sourcing_status(table, "SOURCING_IN_PROGRESS")
    row = next(r for r in queue if r["listing_id"] == "l-s5")
    assert row["internal_auction_site"] == "AUCNET Kyoyuzaiko"

"""Listings data-access layer (todo.md Step 16) — runs against DynamoDB Local."""

import pytest

from db import listings
from db.errors import ValidationError, NotFoundError


def base(**over):
    data = {
        "model": "Daihatsu Mira Cocoa",
        "listing_type": "PRE_ORDER",
        "estimated_total_price_yen": 124202,
    }
    data.update(over)
    return data


def test_create_listing_builds_keys_and_gsis_and_defaults_statuses(table):
    item = listings.create_listing(table, base(listing_id="l-1"))
    assert item["pk"] == "LISTING#l-1"
    assert item["sk"] == "METADATA"
    assert item["status"] == "ACTIVE"
    assert item["gsi1pk"] == "LISTINGTYPE#PRE_ORDER"
    assert item["gsi1sk"].startswith("STATUS#ACTIVE#CREATED#")
    assert item["gsi2pk"] == "MODEL#Daihatsu Mira Cocoa"
    assert item["gsi3pk"] == "SOURCINGSTATUS#SOURCING_IN_PROGRESS"
    assert item["created_at"] == item["updated_at"]


def test_create_listing_rejects_invalid_type_and_missing_required_fields(table):
    with pytest.raises(ValidationError, match="listing_type"):
        listings.create_listing(table, base(listing_type="SOLD"))
    with pytest.raises(ValidationError, match="estimated_total_price_yen"):
        listings.create_listing(table, {"listing_type": "IN_STOCK", "model": "x"})


def test_create_listing_refuses_duplicate_ids(table):
    listings.create_listing(table, base(listing_id="l-dup"))
    with pytest.raises(ValidationError, match="already exists"):
        listings.create_listing(table, base(listing_id="l-dup"))


def test_get_listing_public_shape_and_include_internal(table):
    listings.create_listing(
        table,
        base(
            listing_id="l-2",
            internal_auction_site="AUCNET Kyoyuzaiko",
            internal_lot_no="78711",
        ),
    )

    pub = listings.get_listing(table, "l-2")
    assert pub["model"] == "Daihatsu Mira Cocoa"
    assert "pk" not in pub
    assert "gsi1pk" not in pub
    assert [k for k in pub if k.startswith("internal_")] == []

    staff = listings.get_listing(table, "l-2", include_internal=True)
    assert staff["internal_auction_site"] == "AUCNET Kyoyuzaiko"
    assert staff["internal_lot_no"] == "78711"


def test_get_listing_returns_none_for_unknown_ids(table):
    assert listings.get_listing(table, "nope") is None


def test_list_listings_returns_active_of_type_newest_first(table):
    listings.create_listing(table, base(listing_id="l-a", created_at="2026-08-01T00:00:00Z"))
    listings.create_listing(table, base(listing_id="l-b", created_at="2026-08-03T00:00:00Z"))
    listings.create_listing(table, base(listing_id="l-c", created_at="2026-08-02T00:00:00Z"))
    listings.create_listing(table, base(listing_id="l-arch", status="ARCHIVED"))

    rows = listings.list_listings(table, listing_type="PRE_ORDER")
    ids = [r["listing_id"] for r in rows]
    assert ids.index("l-b") < ids.index("l-c")  # newest fixture first…
    assert ids.index("l-c") < ids.index("l-a")  # …oldest fixture last
    assert "l-arch" not in ids  # ARCHIVED hidden
    assert all("pk" not in r and "gsi1pk" not in r for r in rows)  # public shape


def test_list_listings_by_model_filters_by_model_and_hides_archived(table):
    listings.create_listing(table, base(listing_id="l-m1", model="Daihatsu Tanto"))
    listings.create_listing(
        table, base(listing_id="l-m2", model="Daihatsu Tanto", status="ARCHIVED")
    )
    rows = listings.list_listings_by_model(table, "Daihatsu Tanto")
    assert [r["listing_id"] for r in rows] == ["l-m1"]


def test_update_listing_applies_public_patches_rebuilds_gsi_keys_preserves_internals(table):
    listings.create_listing(
        table,
        base(
            listing_id="l-u",
            internal_wholesale_price_yen=55000,
            created_at="2026-08-01T00:00:00Z",
        ),
    )
    updated = listings.update_listing(
        table,
        "l-u",
        {"listing_type": "IN_STOCK", "estimated_total_price_yen": 130000},
    )
    assert updated["listing_type"] == "IN_STOCK"
    assert updated["estimated_total_price_yen"] == 130000
    assert updated["gsi1pk"] == "LISTINGTYPE#IN_STOCK"  # rebuilt
    assert updated["gsi2pk"] == "MODEL#Daihatsu Mira Cocoa"  # model untouched → kept
    assert updated["internal_wholesale_price_yen"] == 55000  # internals survive
    assert updated["updated_at"] >= updated["created_at"]


def test_update_listing_rejects_unknown_and_refuses_internal_patches(table):
    with pytest.raises(NotFoundError, match="not found"):
        listings.update_listing(table, "ghost", {"model": "x"})
    listings.create_listing(table, base(listing_id="l-u2"))
    with pytest.raises(ValidationError, match="internal_"):
        listings.update_listing(table, "l-u2", {"internal_sourcing_status": "WON"})


def test_archive_listing_soft_deletes_and_hides_from_public_lists(table):
    listings.create_listing(table, base(listing_id="l-arch2"))
    archived = listings.archive_listing(table, "l-arch2")
    assert archived["status"] == "ARCHIVED"
    rows = listings.list_listings(table, listing_type="PRE_ORDER")
    assert all(r["listing_id"] != "l-arch2" for r in rows)
    assert listings.get_listing(table, "l-arch2") is not None  # still gettable


# --- vehicle catalog integration (docs/study/vehicle-catalog.md) ---

def test_create_listing_derives_vehicle_class_from_model(table):
    item = listings.create_listing(table, base(model="Daihatsu Rocky"))
    assert item["vehicle_class"] == "SUV"  # Rocky is one of the 5 non-kei models
    pub = listings.get_listing(table, item["listing_id"])
    assert pub["vehicle_class"] == "SUV"  # public field via the generic serializer


def test_create_listing_rejects_models_outside_the_catalog(table):
    with pytest.raises(ValidationError, match="catalog"):
        listings.create_listing(table, base(model="Toyota Prius"))


def test_update_listing_model_change_rederives_vehicle_class(table):
    item = listings.create_listing(table, base(listing_id="l-vc", model="Daihatsu Tanto"))
    updated = listings.update_listing(table, "l-vc", {"model": "Daihatsu Thor"})
    assert updated["vehicle_class"] == "MPV"
    assert updated["gsi2pk"] == "MODEL#Daihatsu Thor"  # model filter key rebuilt too


def test_update_listing_ignores_staff_supplied_vehicle_class(table):
    listings.create_listing(table, base(listing_id="l-vc2"))
    updated = listings.update_listing(table, "l-vc2", {"vehicle_class": "SUV"})
    assert updated["vehicle_class"] == "KEI"  # always derived from model, never hand-set

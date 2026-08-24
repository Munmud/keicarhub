"""Key builders are the ONLY place key strings exist (docs/data-model.md §2)."""

from db import keys


def test_item_keys():
    assert keys.listing_keys("l1") == {"pk": "LISTING#l1", "sk": "METADATA"}
    assert keys.order_keys("o1") == {"pk": "ORDER#o1", "sk": "METADATA"}
    assert keys.customer_keys("c1") == {"pk": "CUSTOMER#c1", "sk": "METADATA"}
    assert keys.status_event_keys("o1", "2026-08-23T10:00:00Z") == {
        "pk": "ORDER#o1",
        "sk": "STATUSEVENT#2026-08-23T10:00:00Z",
    }
    assert keys.payment_keys("o1", "pay_1") == {"pk": "ORDER#o1", "sk": "PAYMENT#pay_1"}


def test_listing_gsi_keys():
    assert keys.listing_gsi1("PRE_ORDER", "ACTIVE", "2026-08-23T09:00:00Z") == {
        "gsi1pk": "LISTINGTYPE#PRE_ORDER",
        "gsi1sk": "STATUS#ACTIVE#CREATED#2026-08-23T09:00:00Z",
    }
    assert keys.listing_gsi2("Daihatsu Tanto", "l2") == {
        "gsi2pk": "MODEL#Daihatsu Tanto",
        "gsi2sk": "LISTING#l2",
    }
    assert keys.listing_gsi3("SOURCING_IN_PROGRESS", "l2") == {
        "gsi3pk": "SOURCINGSTATUS#SOURCING_IN_PROGRESS",
        "gsi3sk": "LISTING#l2",
    }


def test_customer_email_gsi_lowercases_the_email():
    assert keys.customer_gsi1("A@B.com", "c1") == {
        "gsi1pk": "EMAIL#a@b.com",
        "gsi1sk": "CUSTOMER#c1",
    }


def test_customer_sub_gsi_uses_the_sub_verbatim():
    # Section C (todo.md Steps 22-25): login tokens carry a stable sub; gsi2 is the
    # sub -> customer lookup so /auth/me never needs an email round-trip.
    assert keys.customer_gsi2("11111111-2222-3333-4444-555555555555") == {
        "gsi2pk": "SUB#11111111-2222-3333-4444-555555555555",
        "gsi2sk": "CUSTOMER#11111111-2222-3333-4444-555555555555",
    }


def test_order_gsi_keys_end_with_the_order_id_same_instant_safety():
    assert keys.order_gsi2("c1", "2026-08-23T10:00:00Z", "o1") == {
        "gsi2pk": "CUSTOMER#c1",
        "gsi2sk": "ORDER#2026-08-23T10:00:00Z#o1",
    }
    assert keys.order_gsi3("WON", "2026-08-23T11:00:00Z", "o1") == {
        "gsi3pk": "ORDERSTATUS#WON",
        "gsi3sk": "ORDER#2026-08-23T11:00:00Z#o1",
    }


def test_all_storage_attributes_stay_lowercase_docs_data_model_principle_2():
    items = [
        keys.listing_keys("x"), keys.order_keys("x"), keys.customer_keys("x"),
        keys.listing_gsi1("T", "S", "t"), keys.listing_gsi2("m", "x"),
        keys.listing_gsi3("S", "x"), keys.customer_gsi1("e", "x"),
        keys.customer_gsi2("s"),
        keys.order_gsi2("c", "t", "o"), keys.order_gsi3("S", "t", "o"),
        keys.payment_keys("o", "p"), keys.status_event_keys("o", "t"),
    ]
    for item in items:
        for attr in item:
            assert attr == attr.lower()

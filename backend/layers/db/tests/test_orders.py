"""Orders data-access layer (todo.md Step 17) — CRUD + status machine, against DynamoDB Local."""

import pytest

from db import orders
from db.errors import NotFoundError, ValidationError


def base(**over):
    data = {
        "customer_id": "c-1",
        "listing_id": "l-1",
        "listing_type": "PRE_ORDER",
        "order_kind": "DEPOSIT",
        "deposit_amount_yen": 18630,
        "total_amount_yen": 124202,
    }
    data.update(over)
    return data


class TestOrdersCreateRead:
    def test_create_order_writes_order_and_initial_status_event(self, table):
        result = orders.create_order(table, base(order_id="o-1", created_at="2026-08-23T10:00:00Z"))
        order = result["order"]
        assert order["pk"] == "ORDER#o-1"
        assert order["internal_status"] == "DEPOSIT_PAID"
        assert order["gsi2sk"] == "ORDER#2026-08-23T10:00:00Z#o-1"
        assert order["gsi3pk"] == "ORDERSTATUS#DEPOSIT_PAID"

        history = orders.get_order_status_history(table, "o-1")
        assert len(history) == 1
        assert history[0]["pk"] == "ORDER#o-1"
        assert history[0]["from_status"] is None
        assert history[0]["to_status"] == "DEPOSIT_PAID"
        assert history[0]["changed_by"] == "SYSTEM"

    def test_create_order_validates_kind_type_consistency_and_deposit(self, table):
        with pytest.raises(ValidationError, match="FULL_PAYMENT"):
            orders.create_order(table, base(listing_type="IN_STOCK", order_kind="DEPOSIT"))
        data = base()
        del data["deposit_amount_yen"]
        with pytest.raises(ValidationError, match="deposit_amount_yen"):
            orders.create_order(table, data)

    def test_get_order_public_shape_derived_label_no_internals_no_storage_keys(self, table):
        orders.create_order(table, base(order_id="o-2"))
        pub = orders.get_order(table, "o-2")
        assert pub["status_label"] == "Deposit Received"
        assert "internal_status" not in pub
        assert "pk" not in pub
        assert "gsi3pk" not in pub

        staff = orders.get_order(table, "o-2", include_internal=True)
        assert staff["internal_status"] == "DEPOSIT_PAID"

    def test_get_order_returns_none_for_unknown_ids(self, table):
        assert orders.get_order(table, "ghost") is None

    def test_list_orders_by_customer_returns_newest_first(self, table):
        orders.create_order(
            table, base(order_id="o-a", customer_id="c-list", created_at="2026-08-01T00:00:00Z")
        )
        orders.create_order(
            table, base(order_id="o-b", customer_id="c-list", created_at="2026-08-05T00:00:00Z")
        )
        rows = orders.list_orders_by_customer(table, "c-list")
        assert [r["order_id"] for r in rows] == ["o-b", "o-a"]
        assert all("internal_status" not in r for r in rows)  # public shape

    def test_list_orders_by_status_returns_staff_queue_with_internals(self, table):
        orders.create_order(table, base(order_id="o-q"))
        rows = orders.list_orders_by_status(table, "DEPOSIT_PAID")
        assert "o-q" in [r["order_id"] for r in rows]
        row = next(r for r in rows if r["order_id"] == "o-q")
        assert row["internal_status"] == "DEPOSIT_PAID"


class TestOrdersStatusMachine:
    def test_happy_path_with_history_and_gsi3(self, table):
        orders.create_order(table, base(order_id="o-t"))

        sourcing = orders.transition_status(
            table, "o-t", "SOURCING_IN_PROGRESS", changed_by="staff-1", note="bid submitted"
        )
        assert sourcing["internal_status"] == "SOURCING_IN_PROGRESS"

        won = orders.transition_status(table, "o-t", "WON", changed_by="staff-1")
        assert won["internal_status"] == "WON"
        assert won["gsi3pk"] == "ORDERSTATUS#WON"

        pub = orders.get_order(table, "o-t")
        assert pub["status_label"] == "Car Secured"

        history = orders.get_order_status_history(table, "o-t")
        assert [h["to_status"] for h in history] == [
            "DEPOSIT_PAID",
            "SOURCING_IN_PROGRESS",
            "WON",
        ]
        assert history[1]["from_status"] == "DEPOSIT_PAID"
        assert history[1]["changed_by"] == "staff-1"
        assert history[1]["note"] == "bid submitted"

        still_old_queue = orders.list_orders_by_status(table, "DEPOSIT_PAID")
        assert all(r["order_id"] != "o-t" for r in still_old_queue)

    def test_invalid_transitions_rejected_and_change_nothing(self, table):
        orders.create_order(table, base(order_id="o-bad"))
        with pytest.raises(ValidationError, match="allowed"):
            orders.transition_status(table, "o-bad", "DELIVERED", changed_by="s")
        after = orders.get_order(table, "o-bad", include_internal=True)
        assert after["internal_status"] == "DEPOSIT_PAID"
        assert len(orders.get_order_status_history(table, "o-bad")) == 1

    def test_unknown_target_status_and_unknown_order_rejected(self, table):
        orders.create_order(table, base(order_id="o-x"))
        with pytest.raises(ValidationError, match="status"):
            orders.transition_status(table, "o-x", "TELEPORTED", changed_by="s")
        with pytest.raises(NotFoundError, match="not found"):
            orders.transition_status(table, "ghost", "WON", changed_by="s")

    def test_every_internal_status_maps_to_a_public_label(self):
        labels = orders.ORDER_STATUS_LABELS
        for status in orders.ALLOWED_TRANSITIONS:
            assert isinstance(labels[status], str)
            assert len(labels[status]) > 0
        assert labels["LOST"] == "Car Unavailable"

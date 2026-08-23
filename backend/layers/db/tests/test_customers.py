"""Customers data-access layer (todo.md Step 18) — against DynamoDB Local."""

import pytest

from db import customers
from db.errors import NotFoundError, ValidationError


def test_create_customer_builds_keys_and_email_gsi_and_lowercases_email(table):
    item = customers.create_customer(
        table, {"customer_id": "c-1", "email": "Tanaka@Example.jp", "name": "Tanaka"}
    )
    assert item["pk"] == "CUSTOMER#c-1"
    assert item["sk"] == "METADATA"
    assert item["email"] == "tanaka@example.jp"
    assert item["gsi1pk"] == "EMAIL#tanaka@example.jp"
    assert item["gsi1sk"] == "CUSTOMER#c-1"


def test_create_customer_validates_email_and_name(table):
    with pytest.raises(ValidationError, match="email"):
        customers.create_customer(table, {"email": "nope"})
    with pytest.raises(ValidationError, match="name"):
        customers.create_customer(table, {"email": "a@b.jp"})


def test_duplicate_emails_are_refused(table):
    customers.create_customer(table, {"email": "dup@example.jp", "name": "A"})
    with pytest.raises(ValidationError, match="already"):
        customers.create_customer(table, {"email": "DUP@example.jp", "name": "B"})


def test_get_customer_by_email_case_insensitive_get_customer_public_shape(table):
    customers.create_customer(
        table, {"customer_id": "c-find", "email": "Find@Example.jp", "name": "Sato"}
    )
    hit = customers.get_customer_by_email(table, "find@example.jp")
    assert hit["customer_id"] == "c-find"

    pub = customers.get_customer(table, "c-find")
    assert "pk" not in pub
    assert "gsi1pk" not in pub
    assert pub["email"] == "find@example.jp"


def test_lookups_return_none_for_unknown_email_or_id(table):
    assert customers.get_customer_by_email(table, "ghost@example.jp") is None
    assert customers.get_customer(table, "ghost") is None


def test_update_customer_patches_fields_and_rebuilds_email_gsi(table):
    customers.create_customer(
        table, {"customer_id": "c-upd", "email": "old@example.jp", "name": "Old"}
    )
    updated = customers.update_customer(
        table, "c-upd", {"email": "New@Example.jp", "phone": "090-1234-5678"}
    )
    assert updated["email"] == "new@example.jp"
    assert updated["gsi1pk"] == "EMAIL#new@example.jp"
    assert updated["name"] == "Old"
    assert customers.get_customer_by_email(table, "old@example.jp") is None
    assert customers.get_customer_by_email(table, "new@example.jp") is not None


def test_update_customer_rejects_unknown_ids(table):
    with pytest.raises(NotFoundError, match="not found"):
        customers.update_customer(table, "ghost", {"name": "x"})

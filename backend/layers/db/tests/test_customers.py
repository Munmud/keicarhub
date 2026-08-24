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


# --- Section C: cognito_sub linkage (todo.md Steps 22-25) -----------------------

def test_create_customer_writes_the_sub_gsi_and_is_found_by_sub(table):
    sub = "11111111-2222-3333-4444-555555555555"
    customers.create_customer(
        table, {"customer_id": "c-sub", "email": "sub@example.jp", "name": "Sub", "cognito_sub": sub}
    )
    hit = customers.get_customer_by_sub(table, sub)
    assert hit is not None
    assert hit["customer_id"] == "c-sub"
    assert hit["cognito_sub"] == sub


def test_get_customer_by_sub_returns_none_without_a_sub_or_when_unknown(table):
    assert customers.get_customer_by_sub(table, None) is None
    assert customers.get_customer_by_sub(table, "ghost-sub") is None
    customers.create_customer(table, {"customer_id": "c-nosub", "email": "nosub@example.jp", "name": "N"})
    assert customers.get_customer_by_sub(table, None) is None


def test_update_customer_links_a_sub_and_rebuilds_the_sub_gsi(table):
    customers.create_customer(
        table, {"customer_id": "c-link", "email": "link@example.jp", "name": "Link"}
    )
    updated = customers.update_customer(table, "c-link", {"cognito_sub": "sub-link-1"})
    assert updated["cognito_sub"] == "sub-link-1"
    assert updated["gsi2pk"] == "SUB#sub-link-1"
    assert customers.get_customer_by_sub(table, "sub-link-1")["customer_id"] == "c-link"

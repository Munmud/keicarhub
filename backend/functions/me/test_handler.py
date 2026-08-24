"""TDD red-first (todo.md Step 24 — GET /auth/me).

Contract: claims come from claims_from_event() — the authorizer CONTEXT when the
gateway/sam-local provides it, otherwise by verifying the Authorization header.
Returns the customer's public shape; 401 without/with a bad token; 404 for a valid
token whose sub has no linked row.
"""

import importlib.util
import json
from pathlib import Path

import pytest

import db.customers as customers

from auth import tokens

_SPEC = importlib.util.spec_from_file_location(
    "me_handler", str(Path(__file__).resolve().parent / "handler.py")
)
me = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(me)

ISSUER = "https://cognito-idp.ap-northeast-1.amazonaws.com/local-mock-pool"
AUDIENCE = "local-client"
SECRET = "unit-test-secret-0123456789-0123456789"


def token(sub="sub-me-1"):
    return tokens.issue_token(
        sub, "me@keicarhub.local", ["customers"], issuer=ISSUER, audience=AUDIENCE, secret=SECRET
    )


def call(event):
    return me.handler(event, None)


def body_of(res):
    return json.loads(res["body"])


@pytest.fixture(autouse=True)
def _env(db_env, func_table):
    return None


@pytest.fixture()
def linked_customer(func_table):
    # Tests share the session table — clear any earlier row for this sub first.
    existing = customers.get_customer_by_sub(func_table, "sub-me-1")
    if existing:
        func_table.delete_item(Key={"pk": existing["pk"], "sk": existing["sk"]})
    return customers.create_customer(
        func_table,
        {"customer_id": "c-me", "email": "me@keicarhub.local", "name": "Me", "cognito_sub": "sub-me-1"},
    )


def test_me_returns_the_public_customer_for_a_valid_bearer_token(linked_customer):
    res = call({"headers": {"Authorization": f"Bearer {token()}"}})
    assert res["statusCode"] == 200
    data = body_of(res)
    assert data["customer_id"] == "c-me"
    assert data["email"] == "me@keicarhub.local"
    assert data["cognito_sub"] == "sub-me-1"
    for hidden in ("pk", "sk", "gsi1pk", "gsi2pk", "gsi2sk"):
        assert hidden not in data


def test_me_reads_the_authorizer_context_when_the_gateway_provides_it(linked_customer):
    # payload 2.0 route event: requestContext.authorizer.lambda set by OUR authorizer
    event = {
        "headers": {},
        "requestContext": {"authorizer": {"lambda": {"sub": "sub-me-1", "email": "me@keicarhub.local", "groups": "customers"}}},
    }
    res = call(event)
    assert res["statusCode"] == 200
    assert body_of(res)["customer_id"] == "c-me"


def test_me_without_a_token_is_401():
    assert call({"headers": {}})["statusCode"] == 401


def test_me_with_a_garbage_token_is_401():
    assert call({"headers": {"Authorization": "Bearer garbage"}})["statusCode"] == 401


def test_me_for_an_unlinked_sub_is_404():
    res = call({"headers": {"Authorization": f"Bearer {token('sub-nobody')}"}})
    assert res["statusCode"] == 404

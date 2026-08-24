"""TDD red-first (todo.md Step 22 — customer signup).

AUTH_MODE=local: mock identity (ADR-001) — a customer row is created with a
generated cognito_sub and the password is ignored. The AUTH_MODE=cognito branch
(Phase 2) is Stubber-tested: the pool's SignUp is called before the row is created.
"""

import importlib.util
import json
import re
from pathlib import Path

import pytest
from botocore.stub import Stubber

import db.customers as customers

# Load the sibling handler.py under a unique module name — functions share basenames.
_SPEC = importlib.util.spec_from_file_location(
    "signup_handler", str(Path(__file__).resolve().parent / "handler.py")
)
signup = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(signup)


def event(body):
    return {"body": json.dumps(body)}


def call(body):
    return signup.handler(event(body), None)


def body_of(res):
    return json.loads(res["body"])


@pytest.fixture(autouse=True)
def _env(db_env, func_table):
    return None


def test_signup_creates_the_customer_and_returns_201_with_the_public_shape(func_table):
    res = call({"email": "New@Example.jp", "name": "Hanako", "password": "ignored-locally"})
    assert res["statusCode"] == 201
    data = body_of(res)
    assert data["email"] == "new@example.jp"  # lowercased (db layer contract)
    assert data["name"] == "Hanako"
    assert re.fullmatch(r"[0-9a-f-]{36}", data["customer_id"])
    assert re.fullmatch(r"[0-9a-f-]{36}", data["cognito_sub"])  # generated link sub
    for hidden in ("pk", "sk", "gsi1pk", "gsi2pk"):
        assert hidden not in data

    table_hit = customers.get_customer_by_email(func_table, "new@example.jp")
    assert table_hit["cognito_sub"] == data["cognito_sub"]
    assert customers.get_customer_by_sub(func_table, data["cognito_sub"])["customer_id"] == data["customer_id"]


def test_duplicate_signup_returns_400_without_leaking_state():
    call({"email": "dup@example.jp", "name": "First"})
    res = call({"email": "DUP@example.jp", "name": "Second"})
    assert res["statusCode"] == 400
    assert "already exists" in body_of(res)["error"]


def test_signup_rejects_missing_or_invalid_fields():
    assert call({"name": "No Email"})["statusCode"] == 400
    assert call({"email": "not-an-email"})["statusCode"] == 400
    assert call({"email": "a@b.jp"})["statusCode"] == 400  # name required


def test_signup_rejects_a_malformed_json_body():
    res = signup.handler({"body": "{not-json"}, None)
    assert res["statusCode"] == 400


def test_signup_cognito_mode_calls_the_pool_before_creating_the_row(monkeypatch):
    import boto3

    client = boto3.client("cognito-idp", region_name="ap-northeast-1")
    stubber = Stubber(client)
    monkeypatch.setattr(signup, "_cognito_client", lambda: client)
    monkeypatch.setenv("AUTH_MODE", "cognito")
    monkeypatch.setenv("COGNITO_CLIENT_ID", "test-client-id")

    stubber.add_response(
        "sign_up",
        {"UserConfirmed": False, "UserSub": "pool-sub-1"},
        expected_params={
            "ClientId": "test-client-id",
            "Username": "cognito@example.jp",
            "Password": "hunter22",
            "UserAttributes": [
                {"Name": "email", "Value": "cognito@example.jp"},
                {"Name": "name", "Value": "Cogni"},
                {"Name": "phone_number", "Value": "090-1111-2222"},
            ],
        },
    )
    stubber.activate()
    try:
        res = call({"email": "Cognito@Example.jp", "name": "Cogni", "phone": "090-1111-2222", "password": "hunter22"})
        stubber.assert_no_pending_responses()
    finally:
        stubber.deactivate()
    assert res["statusCode"] == 201
    assert body_of(res)["email"] == "cognito@example.jp"


def test_signup_cognito_mode_requires_a_password(monkeypatch):
    monkeypatch.setenv("AUTH_MODE", "cognito")
    monkeypatch.setenv("COGNITO_CLIENT_ID", "test-client-id")
    res = call({"email": "pw@example.jp", "name": "Pw", "password": "short"})
    assert res["statusCode"] == 400
    assert "password" in body_of(res)["error"]


"""TDD red-first (todo.md Step 23 — customer login).

AUTH_MODE=local: NO credential verification (ADR-001) — the customer is looked up
by email and a verifiable HS256 token (Cognito ID-token shape, sub = the customer's
cognito_sub, groups=["customers"], 1h TTL) is minted. The AUTH_MODE=cognito branch
(Phase 2) is Stubber-tested: USER_PASSWORD_AUTH + lazy row linking via the token sub.
"""

import importlib.util
import json
import time
from pathlib import Path

import jwt as pyjwt
import pytest
from botocore.stub import Stubber

import db.customers as customers

# Mirror functions/conftest.py (importlib mode does not expose conftest as a module).
ISSUER = "https://cognito-idp.ap-northeast-1.amazonaws.com/local-mock-pool"
AUDIENCE = "local-client"
SECRET = "unit-test-secret-0123456789-0123456789"

_SPEC = importlib.util.spec_from_file_location(
    "login_handler", str(Path(__file__).resolve().parent / "handler.py")
)
login = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(login)


def call(body):
    return login.handler({"body": json.dumps(body)}, None)


def body_of(res):
    return json.loads(res["body"])


@pytest.fixture(autouse=True)
def _env(db_env, func_table):
    return None


def test_login_returns_a_verifiable_token_for_a_known_customer(func_table):
    customers.create_customer(
        func_table,
        {"customer_id": "c-1", "email": "hanako@example.jp", "name": "Hanako", "cognito_sub": "sub-1"},
    )
    res = call({"email": "hanako@example.jp"})
    assert res["statusCode"] == 200
    data = body_of(res)
    claims = pyjwt.decode(data["token"], SECRET, algorithms=["HS256"], issuer=ISSUER, audience=AUDIENCE)
    assert claims["sub"] == "sub-1"  # stable across logins — it is the row's sub
    assert claims["cognito:groups"] == ["customers"]
    assert claims["token_use"] == "id"
    assert claims["exp"] - claims["iat"] == 3600
    assert data["expires_in"] == 3600
    assert data["customer"]["email"] == "hanako@example.jp"


def test_login_is_case_insensitive_and_unknown_emails_get_a_generic_401(func_table):
    customers.create_customer(
        func_table, {"customer_id": "c-2", "email": "case@example.jp", "name": "Case", "cognito_sub": "sub-2"}
    )
    assert call({"email": "CASE@example.jp"})["statusCode"] == 200
    res = call({"email": "ghost@example.jp"})
    assert res["statusCode"] == 401
    assert body_of(res)["error"] == "invalid email or password"  # no existence leak


def test_local_login_ignores_passwords_entirely(func_table):
    customers.create_customer(
        func_table, {"customer_id": "c-3", "email": "pw@example.jp", "name": "Pw", "cognito_sub": "sub-3"}
    )
    assert call({"email": "pw@example.jp"})["statusCode"] == 200


def test_login_missing_email_is_a_400():
    assert call({})["statusCode"] == 400


def test_login_legacy_customer_without_sub_falls_back_to_customer_id(func_table):
    customers.create_customer(func_table, {"customer_id": "c-legacy", "email": "legacy@example.jp", "name": "Old"})
    res = call({"email": "legacy@example.jp"})
    assert res["statusCode"] == 200
    claims = pyjwt.decode(body_of(res)["token"], SECRET, algorithms=["HS256"], issuer=ISSUER, audience=AUDIENCE)
    assert claims["sub"] == "c-legacy"


def test_login_cognito_mode_uses_user_password_auth_and_links_the_pool_sub(func_table, monkeypatch):
    import boto3

    client = boto3.client("cognito-idp", region_name="ap-northeast-1")
    stubber = Stubber(client)
    monkeypatch.setattr(login, "_cognito_client", lambda: client)
    monkeypatch.setenv("AUTH_MODE", "cognito")
    monkeypatch.setenv("COGNITO_CLIENT_ID", "test-client-id")

    # Row exists from an earlier signup (placeholder sub) — login must relink it.
    customers.create_customer(
        func_table, {"customer_id": "c-cog", "email": "cog@example.jp", "name": "Cog", "cognito_sub": "placeholder"}
    )
    now = int(time.time())
    id_token = pyjwt.encode(
        {"sub": "pool-sub-9", "email": "cog@example.jp", "token_use": "id", "iat": now, "exp": now + 3600},
        "pool-secret-0123456789-0123456789",
        algorithm="HS256",
    )
    stubber.add_response(
        "initiate_auth",
        {"AuthenticationResult": {"IdToken": id_token, "ExpiresIn": 3600}},
        expected_params={
            "ClientId": "test-client-id",
            "AuthFlow": "USER_PASSWORD_AUTH",
            "AuthParameters": {"USERNAME": "cog@example.jp", "PASSWORD": "hunter22"},
        },
    )
    stubber.activate()
    try:
        res = call({"email": "Cog@Example.jp", "password": "hunter22"})
        stubber.assert_no_pending_responses()
    finally:
        stubber.deactivate()
    assert res["statusCode"] == 200
    assert body_of(res)["token"] == id_token  # pool token passed through
    assert body_of(res)["expires_in"] == 3600
    # The row is now linked to the REAL pool sub (gsi2 lookup works).
    assert customers.get_customer_by_sub(func_table, "pool-sub-9")["customer_id"] == "c-cog"


def test_login_cognito_mode_maps_denials_to_a_generic_401(monkeypatch):
    import boto3

    client = boto3.client("cognito-idp", region_name="ap-northeast-1")
    stubber = Stubber(client)
    monkeypatch.setattr(login, "_cognito_client", lambda: client)
    monkeypatch.setenv("AUTH_MODE", "cognito")
    monkeypatch.setenv("COGNITO_CLIENT_ID", "test-client-id")

    stubber.add_client_error("initiate_auth", service_error_code="NotAuthorizedException")
    stubber.activate()
    try:
        res = call({"email": "cog@example.jp", "password": "wrong"})
    finally:
        stubber.deactivate()
    assert res["statusCode"] == 401
    assert body_of(res)["error"] == "invalid email or password"


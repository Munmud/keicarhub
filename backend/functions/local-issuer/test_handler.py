"""TDD red-first: written BEFORE handler.py exists (todo.md Step 6 — local mock JWT issuer).
Contract: tokens must mimic a Cognito ID token's claim shape (docs/decisions/local-auth.md)."""

import importlib.util
import json
import re
from pathlib import Path

import jwt as pyjwt
import pytest

# Load the sibling handler.py under a unique module name — functions share basenames.
_SPEC = importlib.util.spec_from_file_location(
    "issuer_handler", str(Path(__file__).resolve().parent / "handler.py")
)
handler_module = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(handler_module)
handler = handler_module.handler

SECRET = "local-dev-only-secret"
ISSUER = "https://cognito-idp.ap-northeast-1.amazonaws.com/local-mock-pool"
AUDIENCE = "local-client"


def event(body):
    return {"body": json.dumps(body)}


def decode(token):
    return pyjwt.decode(token, SECRET, algorithms=["HS256"], issuer=ISSUER, audience=AUDIENCE)


@pytest.fixture(autouse=True)
def _env(monkeypatch):
    monkeypatch.setenv("LOCAL_JWT_SECRET", SECRET)
    monkeypatch.setenv("TOKEN_ISSUER", ISSUER)
    monkeypatch.setenv("TOKEN_AUDIENCE", AUDIENCE)


def test_issues_a_verifiable_hs256_jws_compact_token():
    res = handler(event({"email": "demo@keicarhub.local"}), None)
    assert res["statusCode"] == 200
    token = json.loads(res["body"])["token"]
    assert len(token.split(".")) == 3
    header = pyjwt.get_unverified_header(token)
    assert header["alg"] == "HS256"
    assert decode(token)["email"] == "demo@keicarhub.local"


def test_mimics_the_cognito_id_token_claim_shape():
    res = handler(event({"email": "demo@keicarhub.local"}), None)
    token = json.loads(res["body"])["token"]
    payload = decode(token)
    assert payload["token_use"] == "id"
    assert payload["cognito:username"] == "demo@keicarhub.local"
    assert payload["cognito:groups"] == ["customers"]
    assert re.fullmatch(r"[0-9a-f-]{36}", payload["sub"])
    assert payload["exp"] - payload["iat"] == 3600


def test_honors_an_explicit_groups_claim_for_role_testing():
    res = handler(event({"email": "staff@keicarhub.local", "groups": ["staff"]}), None)
    token = json.loads(res["body"])["token"]
    assert decode(token)["cognito:groups"] == ["staff"]


def test_rejects_a_missing_email_with_400_and_json_error_body():
    res = handler(event({}), None)
    assert res["statusCode"] == 400
    assert re.search("email", json.loads(res["body"])["error"], re.IGNORECASE)


def test_rejects_a_malformed_json_body_with_400():
    res = handler({"body": "{not-json"}, None)
    assert res["statusCode"] == 400

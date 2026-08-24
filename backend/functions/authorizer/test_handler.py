"""TDD red-first (todo.md Steps 24/25 — HTTP API Lambda authorizer).

Synthetic payload-format-2.0 events (what API Gateway AND sam local send to a Lambda
authorizer — the HTTP request itself, so claims come from verifying the Authorization
header directly; requestContext.authorizer only appears on ROUTE handlers).
Contract: {isAuthorized, context{sub, email, groups}} — context values must be
SCALARS (HTTP API restriction): groups is comma-joined. /admin/* additionally
requires the staff group (Step 25). A denial is isAuthorized:false — the gateway
answers 401/403; the authorizer itself must NEVER raise.
"""

import importlib.util
from pathlib import Path

import pytest

from auth import tokens

_SPEC = importlib.util.spec_from_file_location(
    "authorizer_handler", str(Path(__file__).resolve().parent / "handler.py")
)
authorizer = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(authorizer)

ISSUER = "https://cognito-idp.ap-northeast-1.amazonaws.com/local-mock-pool"
AUDIENCE = "local-client"
SECRET = "unit-test-secret-0123456789-0123456789"


@pytest.fixture(autouse=True)
def _env(db_env):  # verify_token reads TOKEN_*/AUTH_MODE from the environment
    return None


def token(groups=("customers",), **over):
    kwargs = {
        "sub": "11111111-2222-3333-4444-555555555555",
        "email": "demo@keicarhub.local",
        "groups": list(groups),
        "issuer": ISSUER,
        "audience": AUDIENCE,
        "secret": SECRET,
    }
    kwargs.update(over)
    return tokens.issue_token(**kwargs)


def v2_event(path, headers=None):
    return {"version": "2.0", "rawPath": path, "headers": headers or {}}


def call(path, headers):
    return authorizer.handler(v2_event(path, headers), None)


def test_valid_customer_token_is_authorized_with_a_scalar_context():
    res = call("/auth/me", {"authorization": f"Bearer {token()}"})
    assert res == {
        "isAuthorized": True,
        "context": {
            "sub": "11111111-2222-3333-4444-555555555555",
            "email": "demo@keicarhub.local",
            "groups": "customers",  # comma-joined: HTTP API context values must be scalars
        },
    }


def test_missing_garbage_or_non_bearer_headers_are_denied():
    for headers in ({}, {"authorization": "Bearer garbage"}, {"authorization": "Basic xyz"}, None):
        res = call("/auth/me", headers)
        assert res == {"isAuthorized": False}


def test_expired_tokens_are_denied():
    import time

    res = call("/auth/me", {"authorization": f"Bearer {token(now=int(time.time()) - 7200)}"})
    assert res == {"isAuthorized": False}


def test_admin_paths_require_the_staff_group():
    denied = call("/admin/listings", {"authorization": f"Bearer {token(('customers',))}"})
    assert denied == {"isAuthorized": False}

    allowed = call("/admin/listings", {"authorization": f"Bearer {token(('staff',))}"})
    assert allowed["isAuthorized"] is True
    assert allowed["context"]["groups"] == "staff"


def test_the_bare_admin_path_is_protected_too():
    assert call("/admin", {"authorization": f"Bearer {token()}"}) == {"isAuthorized": False}


def test_non_admin_paths_accept_any_valid_token():
    assert call("/listings", {"authorization": f"Bearer {token()}"})["isAuthorized"] is True

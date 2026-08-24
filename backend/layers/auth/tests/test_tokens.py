"""Auth token helpers (todo.md Steps 22-25) — TDD red-first, written BEFORE
python/auth/tokens.py exists.

Contract (docs/decisions/local-auth.md):
- issue_token() mints the SAME Cognito ID-token claim shape the Step 6 mock issuer emits.
- verify_token() checks signature, issuer, audience, expiry AND token_use == "id".
- AUTH_MODE=cognito routes to JWKS/RS256 (Phase 2) — same claims either way.
- claims_from_event() prefers the authorizer context (prod API GW / sam local emulation)
  and falls back to verifying the raw Authorization header (defense in depth).
"""

import time

import jwt as pyjwt
import pytest

from auth import tokens

SECRET = "unit-test-secret-0123456789-0123456789"  # >= 32 bytes: no weak-key warning
ISSUER = "https://cognito-idp.ap-northeast-1.amazonaws.com/local-mock-pool"
AUDIENCE = "local-client"


@pytest.fixture(autouse=True)
def _env(monkeypatch):
    monkeypatch.setenv("AUTH_MODE", "local")
    monkeypatch.setenv("TOKEN_ISSUER", ISSUER)
    monkeypatch.setenv("TOKEN_AUDIENCE", AUDIENCE)
    monkeypatch.setenv("LOCAL_JWT_SECRET", SECRET)


def issue(**over):
    kwargs = {
        "sub": "11111111-2222-3333-4444-555555555555",
        "email": "demo@keicarhub.local",
        "groups": ["customers"],
        "issuer": ISSUER,
        "audience": AUDIENCE,
        "secret": SECRET,
    }
    kwargs.update(over)
    return tokens.issue_token(**kwargs)


# --- issuing --------------------------------------------------------------------

def test_issue_token_mimics_the_cognito_id_token_claim_shape():
    token = issue()
    claims = pyjwt.decode(token, SECRET, algorithms=["HS256"], issuer=ISSUER, audience=AUDIENCE)
    assert claims["token_use"] == "id"
    assert claims["email"] == "demo@keicarhub.local"
    assert claims["cognito:username"] == "demo@keicarhub.local"
    assert claims["cognito:groups"] == ["customers"]
    assert claims["sub"] == "11111111-2222-3333-4444-555555555555"
    assert claims["exp"] - claims["iat"] == 3600


def test_issue_token_accepts_an_explicit_now_for_deterministic_tests():
    token = issue(now=1_000_000, ttl=60)
    claims = pyjwt.decode(
        token,
        SECRET,
        algorithms=["HS256"],
        issuer=ISSUER,
        audience=AUDIENCE,
        options={"verify_exp": False},  # deterministic 1970 timestamps — expiry not under test here
    )
    assert claims["iat"] == 1_000_000
    assert claims["exp"] == 1_000_060


# --- verifying (local HS256 mode) -----------------------------------------------

def test_verify_token_round_trips_a_locally_issued_token():
    claims = tokens.verify_token(issue())
    assert claims["sub"] == "11111111-2222-3333-4444-555555555555"
    assert claims["cognito:groups"] == ["customers"]


def test_verify_token_rejects_expired_tokens():
    with pytest.raises(tokens.AuthError, match="invalid token"):
        tokens.verify_token(issue(now=int(time.time()) - 7200))


def test_verify_token_rejects_a_tampered_signature():
    with pytest.raises(tokens.AuthError):
        tokens.verify_token(issue()[:-3] + "xyz")


def test_verify_token_rejects_a_foreign_issuer():
    with pytest.raises(tokens.AuthError):
        tokens.verify_token(issue(issuer="https://cognito-idp.ap-northeast-1.amazonaws.com/other-pool"))


def test_verify_token_rejects_a_foreign_audience():
    with pytest.raises(tokens.AuthError):
        tokens.verify_token(issue(audience="someone-elses-client"))


def test_verify_token_rejects_tokens_whose_token_use_is_not_id():
    now = int(time.time())
    token = pyjwt.encode(
        {"token_use": "access", "sub": "s", "iss": ISSUER, "aud": AUDIENCE, "iat": now, "exp": now + 60},
        SECRET,
        algorithm="HS256",
    )
    with pytest.raises(tokens.AuthError, match="token_use"):
        tokens.verify_token(token)


def test_verify_token_requires_a_non_empty_token():
    with pytest.raises(tokens.AuthError, match="missing"):
        tokens.verify_token(None)
    with pytest.raises(tokens.AuthError, match="missing"):
        tokens.verify_token("   ")


def test_verify_token_cognito_mode_routes_to_the_jwks_verifier(monkeypatch):
    calls = []

    def fake_jwks(token, issuer, audience):
        calls.append((token, issuer, audience))
        return {"sub": "from-jwks", "token_use": "id"}

    monkeypatch.setattr(tokens, "_verify_cognito", fake_jwks)
    monkeypatch.setenv("AUTH_MODE", "cognito")
    token = issue()
    claims = tokens.verify_token(token)
    assert claims["sub"] == "from-jwks"
    assert len(calls) == 1
    assert calls[0][0] == token  # the token is passed through verbatim
    assert calls[0][1:] == (ISSUER, AUDIENCE)


# --- extracting from events -----------------------------------------------------

def test_bearer_token_reads_case_insensitive_headers():
    assert tokens.bearer_token({"Authorization": "Bearer abc.def"}) == "abc.def"
    assert tokens.bearer_token({"authorization": "bearer abc.def"}) == "abc.def"
    assert tokens.bearer_token({"Authorization": "abc.def"}) is None
    assert tokens.bearer_token({}) is None
    assert tokens.bearer_token(None) is None


def test_claims_from_event_prefers_the_authorizer_context():
    event = {
        "headers": {"authorization": "Bearer ignored-when-context-present"},
        "requestContext": {
            "authorizer": {"lambda": {"sub": "ctx-sub", "email": "a@b.jp", "groups": "customers,staff"}}
        },
    }
    claims = tokens.claims_from_event(event)
    assert claims["sub"] == "ctx-sub"
    assert claims["cognito:groups"] == ["customers", "staff"]


def test_claims_from_event_falls_back_to_the_bearer_header():
    event = {"headers": {"Authorization": f"Bearer {issue()}"}, "requestContext": {}}
    claims = tokens.claims_from_event(event)
    assert claims["sub"] == "11111111-2222-3333-4444-555555555555"


def test_claims_from_event_without_any_token_raises():
    with pytest.raises(tokens.AuthError, match="missing bearer token"):
        tokens.claims_from_event({"headers": {}, "requestContext": {}})


def test_claims_from_event_rejects_an_invalid_header_token():
    event = {"headers": {"Authorization": "Bearer not-a-jwt"}, "requestContext": {}}
    with pytest.raises(tokens.AuthError):
        tokens.claims_from_event(event)


# --- roles ----------------------------------------------------------------------

def test_require_staff_denies_customers_and_allows_staff():
    with pytest.raises(tokens.AuthError) as err:
        tokens.require_staff({"cognito:groups": ["customers"]})
    assert err.value.status_code == 403
    tokens.require_staff({"cognito:groups": ["customers", "staff"]})  # no raise
    tokens.require_staff({"groups": "staff"})  # authorizer-context shape also works


def test_groups_of_handles_lists_strings_and_missing():
    assert tokens.groups_of({"cognito:groups": ["a", "b"]}) == ["a", "b"]
    assert tokens.groups_of({"groups": "a,b"}) == ["a", "b"]
    assert tokens.groups_of({}) == []


"""Token issue/verify/extract helpers (todo.md Steps 22-25, docs/decisions/local-auth.md).

Two verification modes, switched ONLY by the AUTH_MODE env var (template parameter
AuthMode — a plain !Ref, the pattern that resolves reliably in sam local):

- AUTH_MODE=local   HS256 with the shared LOCAL_JWT_SECRET. This is the Phase 1 mock;
                    issue_token() mints the SAME Cognito ID-token claim shape the
                    Step 6 local-issuer emits (that function stays untouched and
                    byte-stable — this module is the shared core for NEW code).
- AUTH_MODE=cognito RS256 against the User Pool's JWKS endpoint (Phase 2). Application
                    code reads the same claim names either way, so flipping the
                    parameter is the entire Phase 2 change (AGENTS.md rule 4).
"""

import os
from datetime import datetime, timezone

import jwt

TOKEN_TTL_SECONDS = 3600
DEFAULT_ISSUER = "https://cognito-idp.ap-northeast-1.amazonaws.com/local-mock-pool"
DEFAULT_AUDIENCE = "local-client"
DEFAULT_LOCAL_SECRET = "local-dev-only-secret"
STAFF_GROUP = "staff"


class AuthError(Exception):
    """Missing/invalid token or insufficient role. Handlers map to 401 (default)
    or 403 (require_staff)."""

    def __init__(self, message, status_code=401):
        super().__init__(message)
        self.status_code = status_code


# --- issuing ---------------------------------------------------------------------

def issue_token(sub, email, groups, *, issuer, audience, secret, now=None, ttl=TOKEN_TTL_SECONDS):
    """Mint an HS256 JWT with the Cognito ID-token claim shape (ADR-001 table)."""
    now = int(datetime.now(timezone.utc).timestamp()) if now is None else int(now)
    return jwt.encode(
        {
            "token_use": "id",
            "email": email,
            "cognito:username": email,
            "cognito:groups": list(groups),
            "sub": sub,
            "iss": issuer,
            "aud": audience,
            "iat": now,
            "exp": now + int(ttl),
        },
        secret,
        algorithm="HS256",
    )


# --- verifying -------------------------------------------------------------------

def _verify_local(token, issuer, audience, secret):
    return jwt.decode(
        token, secret, algorithms=["HS256"], issuer=issuer, audience=audience
    )


def _verify_cognito(token, issuer, audience):
    # Phase 2 path: fetch the pool's public keys and verify RS256.
    # Needs PyJWT[crypto] (Phase 2 bumps the per-function requirements.txt — SAM
    # installs function deps only, never layer deps).
    key_set = jwt.PyJWKClient(f"{issuer.rstrip('/')}/.well-known/jwks.json")
    key = key_set.get_signing_key_from_jwt(token)
    return jwt.decode(token, key.key, algorithms=["RS256"], issuer=issuer, audience=audience)


def verify_token(token):
    """Verify signature, issuer, audience, expiry AND token_use=='id'.

    Returns the claims dict; raises AuthError on anything else.
    """
    if not token or not str(token).strip():
        raise AuthError("missing bearer token")
    token = str(token).strip()
    issuer = os.environ.get("TOKEN_ISSUER") or DEFAULT_ISSUER
    audience = os.environ.get("TOKEN_AUDIENCE") or DEFAULT_AUDIENCE
    mode = os.environ.get("AUTH_MODE", "local")
    try:
        if mode == "cognito":
            claims = _verify_cognito(token, issuer, audience)
        else:
            claims = _verify_local(
                token,
                issuer,
                audience,
                os.environ.get("LOCAL_JWT_SECRET") or DEFAULT_LOCAL_SECRET,
            )
    except jwt.PyJWTError as err:
        raise AuthError(f"invalid token: {err}") from err
    if claims.get("token_use") != "id":
        raise AuthError("token_use must be 'id'")
    return claims


# --- extracting from events --------------------------------------------------------

def bearer_token(headers):
    """Pull the token out of an Authorization: Bearer header (case-insensitive —
    HTTP API lowercases header names, sam local may not). None when absent."""
    if not isinstance(headers, dict):
        return None
    value = next((v for k, v in headers.items() if k.lower() == "authorization"), None)
    if not value or not value.lower().startswith("bearer "):
        return None
    return value[7:].strip()


def groups_of(claims):
    """Groups as a list regardless of source shape: real token claims carry
    cognito:groups (list); authorizer context carries groups (comma string)."""
    raw = claims.get("cognito:groups", claims.get("groups")) or []
    if isinstance(raw, str):
        return [g for g in raw.split(",") if g]
    return list(raw)


def claims_from_event(event):
    """Claims for a backend handler, from the authorizer context when present
    (prod API Gateway AND sam local authorizer emulation put them in
    requestContext.authorizer.lambda), otherwise by verifying the raw
    Authorization header ourselves — defense in depth that also keeps the local
    loop correct if authorizer emulation ever misbehaves.

    Always returns claims with cognito:groups normalized to a list.
    """
    event = event or {}
    ctx = ((event.get("requestContext") or {}).get("authorizer") or {}).get("lambda")
    if isinstance(ctx, dict) and ctx.get("sub"):
        claims = dict(ctx)
        claims["cognito:groups"] = groups_of(claims)
        return claims
    token = bearer_token(event.get("headers"))
    if token is None:
        raise AuthError("missing bearer token")
    return verify_token(token)


def require_staff(claims):
    """Step 25 role gate: raises AuthError(403) unless the staff group is present."""
    if STAFF_GROUP not in groups_of(claims):
        raise AuthError("staff role required", status_code=403)

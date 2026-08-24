#!/usr/bin/env python
# Step 26 - verifies the full auth flow against the local stack in one shot:
#   signup -> duplicate 400 -> login (signed 1h token, stable sub) -> GET /auth/me
#   with the token -> /auth/me denied with NO/garbage/EXPIRED token -> a local-issuer
#   STAFF token passes the authorizer. Pure stdlib (urllib + hmac) - the expired
#   token is crafted and correctly signed locally, proving expiry is enforced.
# NOTE: keep this file ASCII-only (Windows PowerShell 5.1 reads BOM-less files as ANSI).
# NOTE: denials accept 401 OR 403 - sam local authorizer emulation may emit either
# (aws/aws-sam-cli#9087). Exit code 0 only when every check passes.

import base64
import hashlib
import hmac
import json
import os
import sys
import time
import urllib.error
import urllib.request

API = os.environ.get("API_BASE_URL", "http://localhost:3000")
WEB_ORIGIN = os.environ.get("WEB_ORIGIN", "http://localhost:5173")

ISSUER = "https://cognito-idp.ap-northeast-1.amazonaws.com/local-mock-pool"
AUDIENCE = "local-client"
SECRET = "local-dev-only-secret"  # matches infra/template.yaml (local-only by construction)

results = []
state = {}


def call(path, method="GET", headers=None, body=None):
    # 30s: sam local pays a Docker cold start per function on first invocation
    request = urllib.request.Request(API + path, data=body, method=method, headers=headers or {})
    try:
        res = urllib.request.urlopen(request, timeout=30)
        return res.status, res.read().decode("utf-8")
    except urllib.error.HTTPError as err:
        return err.code, err.read().decode("utf-8")


def json_body(path, payload, method="POST"):
    return call(
        path,
        method=method,
        headers={"content-type": "application/json", "Origin": WEB_ORIGIN},
        body=json.dumps(payload).encode("utf-8"),
    )


def b64url(raw):
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


def token_payload(token):
    part = token.split(".")[1]
    return json.loads(base64.urlsafe_b64decode(part + "=" * (-len(part) % 4)).decode("utf-8"))


def craft_token(claims):
    """HMAC-SHA256 JWT forged with the local secret - only expiry is wrong."""
    header = b64url(json.dumps({"alg": "HS256", "typ": "JWT"}).encode("utf-8"))
    payload = b64url(json.dumps(claims).encode("utf-8"))
    signing_input = header + "." + payload
    signature = hmac.new(SECRET.encode("utf-8"), signing_input.encode("ascii"), hashlib.sha256).digest()
    return signing_input + "." + b64url(signature)


def step(name, fn):
    try:
        detail = fn()
        results.append((name, True))
        print("PASS  " + name + (f" - {detail}" if detail else ""))
    except Exception as err:  # noqa: BLE001 - the script reports, never crashes
        results.append((name, False))
        print(f"FAIL  {name} - {err}", file=sys.stderr)


def expect_denied(status, body):
    if status not in (401, 403):
        raise RuntimeError(f"expected 401/403 denial, got {status} ({body[:80]})")
    return f"denied with {status}"


print(f"Verifying auth flow (API: {API})\n")

EMAIL = "auth-flow-{}@verify.local".format(int(time.time()))


def check_signup():
    status, body = json_body("/auth/signup", {"email": EMAIL, "name": "Auth Flow", "password": "not-checked-locally"})
    if status != 201:
        raise RuntimeError(f"status {status} ({body[:120]})")
    data = json.loads(body)
    for field in ("customer_id", "cognito_sub", "email"):
        if not data.get(field):
            raise RuntimeError(f"missing field {field}")
    for hidden in ("pk", "sk", "gsi1pk", "gsi2pk", "gsi2sk"):
        if hidden in data:
            raise RuntimeError(f"storage key leaked into the response: {hidden}")
    state["cognito_sub"] = data["cognito_sub"]
    return f"customer_id={data['customer_id'][:8]}... sub={data['cognito_sub'][:8]}..."


def check_duplicate_signup():
    status, body = json_body("/auth/signup", {"email": EMAIL.upper(), "name": "Imposter"})
    if status != 400:
        raise RuntimeError(f"expected 400 for duplicate, got {status} ({body[:80]})")
    return "rejected (case-insensitive email collision)"


def check_login():
    status, body = json_body("/auth/login", {"email": EMAIL, "password": "anything-locally"})
    if status != 200:
        raise RuntimeError(f"status {status} ({body[:120]})")
    data = json.loads(body)
    claims = token_payload(data["token"])
    if claims.get("sub") != state["cognito_sub"]:
        raise RuntimeError("login sub does not match the signup sub (stability broken)")
    if claims.get("cognito:groups") != ["customers"]:
        raise RuntimeError(f"groups = {claims.get('cognito:groups')}, expected ['customers']")
    if claims.get("exp", 0) - claims.get("iat", 0) != 3600:
        raise RuntimeError("token TTL is not 1h")
    if claims.get("token_use") != "id":
        raise RuntimeError("token_use is not 'id'")
    state["token"] = data["token"]
    return f"sub={claims['sub'][:8]}... groups=customers ttl=1h"


def check_me_with_token():
    status, body = call("/auth/me", headers={"Authorization": "Bearer " + state["token"]})
    if status != 200:
        raise RuntimeError(f"status {status} ({body[:120]})")
    data = json.loads(body)
    if data.get("cognito_sub") != state["cognito_sub"]:
        raise RuntimeError("wrong customer returned by /auth/me")
    if data.get("email") != EMAIL:
        raise RuntimeError("wrong email returned by /auth/me")
    return f"authorized as {EMAIL}"


def check_me_without_token():
    status, body = call("/auth/me")
    return expect_denied(status, body)


def check_me_garbage_token():
    status, body = call("/auth/me", headers={"Authorization": "Bearer not-a-jwt"})
    return expect_denied(status, body)


def check_me_expired_token():
    now = int(time.time())
    expired = craft_token(
        {
            "token_use": "id",
            "sub": state["cognito_sub"],
            "email": EMAIL,
            "cognito:username": EMAIL,
            "cognito:groups": ["customers"],
            "iss": ISSUER,
            "aud": AUDIENCE,
            "iat": now - 7200,
            "exp": now - 3600,
        }
    )
    status, body = call("/auth/me", headers={"Authorization": "Bearer " + expired})
    return expect_denied(status, body)


def check_staff_token_passes_authorizer():
    status, body = json_body("/local-auth/token", {"email": "staff@keicarhub.local", "groups": ["staff"]})
    if status != 200:
        raise RuntimeError(f"local issuer failed: {status} ({body[:80]})")
    staff = json.loads(body)["token"]
    if token_payload(staff).get("cognito:groups") != ["staff"]:
        raise RuntimeError("issuer did not mint the staff group")
    status, body = call("/auth/me", headers={"Authorization": "Bearer " + staff})
    if status not in (200, 404):
        # 404 = token passed the authorizer but staff have no CUSTOMER row (by design).
        # /admin/* gating itself is e2e-exercised from Step 31 on (first admin route).
        raise RuntimeError(f"expected 200/404 for a valid staff token, got {status} ({body[:80]})")
    return f"accepted (status {status}: authorized, no customer row linked)"


step("POST /auth/signup creates the customer (201, public shape)", check_signup)
step("duplicate signup is rejected with 400", check_duplicate_signup)
step("POST /auth/login returns a signed 1h token with the stable sub", check_login)
step("GET /auth/me accepts the bearer token and returns the profile", check_me_with_token)
step("GET /auth/me without a token is denied (401/403)", check_me_without_token)
step("GET /auth/me with a garbage token is denied (401/403)", check_me_garbage_token)
step("GET /auth/me with an EXPIRED correctly-signed token is denied", check_me_expired_token)
step("local-issuer STAFF token passes the authorizer", check_staff_token_passes_authorizer)

failed = sum(1 for _, ok in results if not ok)
print(f"\n{len(results) - failed}/{len(results)} checks passed.")
if failed:
    print(
        "Auth flow FAILED. Ensure: docker compose up -d | table script | scripts/start-local-api.ps1",
        file=sys.stderr,
    )
    sys.exit(1)
print("Auth flow OK: signup -> login -> protected-route accept/reject all verified.")

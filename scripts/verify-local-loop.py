#!/usr/bin/env python
# Step 12 - verifies the full local loop in one shot:
#   frontend dev server (:5173) -> sam local HTTP API (:3000) -> DynamoDB Local (:8000)
# Pure stdlib (urllib) - no SDK needed. Exits non-zero on any failure.

import base64
import json
import os
import re
import sys
import urllib.request

API = os.environ.get("API_BASE_URL", "http://localhost:3000")
WEB_ORIGIN = os.environ.get("WEB_ORIGIN", "http://localhost:5173")

results = []


def fetch(url, method="GET", headers=None, body=None):
    request = urllib.request.Request(url, data=body, method=method, headers=headers or {})
    return urllib.request.urlopen(request, timeout=10)


def step(name, fn):
    try:
        detail = fn()
        results.append((name, True))
        print(f"PASS  {name}" + (f" - {detail}" if detail else ""))
    except Exception as err:  # noqa: BLE001 - the loop reports, never crashes
        results.append((name, False))
        print(f"FAIL  {name} - {err}", file=sys.stderr)


print(f"Verifying local loop (API: {API}, web: {WEB_ORIGIN})\n")


def check_hello():
    res = fetch(f"{API}/hello", headers={"Origin": WEB_ORIGIN})
    if res.status != 200:
        raise RuntimeError(f"status {res.status}")
    allow_origin = res.headers.get("access-control-allow-origin")
    if not allow_origin or "5173" not in allow_origin:
        raise RuntimeError(f"missing CORS allow-origin (got '{allow_origin}')")
    body = json.loads(res.read().decode("utf-8"))
    if not re.search("keicarhub", body.get("message") or "", re.IGNORECASE):
        raise RuntimeError(f"unexpected message: {body.get('message')}")
    return f'message="{body["message"]}"'


def check_health():
    res = fetch(f"{API}/health")
    if res.status != 200:
        raise RuntimeError(f"status {res.status}")
    body = json.loads(res.read().decode("utf-8"))
    if body.get("status") != "ok":
        raise RuntimeError(f"status field = {body.get('status')}")
    if body.get("table") != "keicarhub-local-main":
        raise RuntimeError(f"wrong table: {body.get('table')}")
    return f'dynamo table="{body["table"]}" itemCount={body["itemCount"]}'


def check_token():
    res = fetch(
        f"{API}/local-auth/token",
        method="POST",
        headers={"content-type": "application/json", "Origin": WEB_ORIGIN},
        body=json.dumps({"email": "demo@keicarhub.local"}).encode("utf-8"),
    )
    if res.status != 200:
        raise RuntimeError(f"status {res.status}")
    body = json.loads(res.read().decode("utf-8"))
    parts = (body.get("token") or "").split(".")
    if len(parts) != 3:
        raise RuntimeError("token is not a JWS compact token (expected 3 segments)")
    payload_b64 = parts[1] + "=" * (-len(parts[1]) % 4)  # re-pad base64url
    payload = json.loads(base64.urlsafe_b64decode(payload_b64).decode("utf-8"))
    for claim in ("sub", "iss", "aud", "token_use", "email", "cognito:groups", "iat", "exp"):
        if claim not in payload:
            raise RuntimeError(f"missing claim '{claim}'")
    groups = ",".join(payload["cognito:groups"])
    return f"claims ok (sub={payload['sub'][:8]}..., groups={groups})"


def check_spa():
    res = fetch(WEB_ORIGIN)
    if res.status != 200:
        raise RuntimeError(f"status {res.status}")
    html = res.read().decode("utf-8")
    if '<div id="root">' not in html:
        raise RuntimeError("unexpected HTML (missing #root mount point)")
    return f"{WEB_ORIGIN} serves index.html"


step("GET /hello returns 200 with CORS for the dev origin", check_hello)
step("GET /health reaches DynamoDB Local through sam local", check_health)
step("POST /local-auth/token issues a Cognito-shaped JWT", check_token)
step("frontend dev server is serving the SPA", check_spa)

failed = sum(1 for _, ok in results if not ok)
print(f"\n{len(results) - failed}/{len(results)} checks passed.")
if failed:
    print(
        "Local loop FAILED. Ensure: docker compose up -d | table script | sam local start-api | npm run dev",
        file=sys.stderr,
    )
    sys.exit(1)
print("Local loop OK: SPA -> sam local API -> DynamoDB Local all verified.")

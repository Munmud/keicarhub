"""HTTP API Lambda authorizer (todo.md Steps 24/25).

Payload-format 2.0 + simple responses: return {isAuthorized, context} — context
values MUST be scalars (HTTP API restriction), so groups is comma-joined.

Claims come from auth.tokens.claims_from_event: with payload 2.0 the authorizer
receives the raw HTTP request, so it verifies the Authorization header itself —
which is ALSO the defense-in-depth fallback for route handlers when sam local's
authorizer emulation misbehaves (open bugs #7613/#9087).

/admin* additionally requires the staff group (Step 25). A denial is
{isAuthorized: false} — never an exception; the gateway answers 401/403.
"""

from auth.tokens import STAFF_GROUP, claims_from_event, groups_of


def _is_admin_path(path):
    return path == "/admin" or path.startswith("/admin/")


def handler(event, context):
    try:
        claims = claims_from_event(event)
    except Exception:  # noqa: BLE001 — deny on ANY problem; raising would 500 the route
        return {"isAuthorized": False}
    path = (event or {}).get("rawPath") or (event or {}).get("path") or ""
    if _is_admin_path(path) and STAFF_GROUP not in groups_of(claims):
        return {"isAuthorized": False}
    return {
        "isAuthorized": True,
        "context": {
            "sub": str(claims["sub"]),
            "email": str(claims.get("email") or ""),
            "groups": ",".join(groups_of(claims)),
        },
    }

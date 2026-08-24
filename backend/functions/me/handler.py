"""GET /auth/me (todo.md Step 24) — the current customer's public profile.

Claims via auth.tokens.claims_from_event: prefers the authorizer context
(requestContext.authorizer.lambda — set by our JwtAuth Lambda authorizer in prod
AND sam local), falls back to verifying the Authorization header directly (local
robustness). 401 without/with a bad token; 404 for a valid token with no linked row.
"""

import json
import os

from auth.tokens import AuthError, claims_from_event
from db import customers
from db.client import create_resource
from db.serialize import assert_no_internal_leak, to_public


def _response(status_code, payload):
    return {
        "statusCode": status_code,
        "headers": {"content-type": "application/json"},
        "body": json.dumps(payload),
    }


def _table():
    # '' (prod) means "no override" — the SDK uses the real AWS endpoint.
    resource = create_resource(endpoint_url=os.environ.get("DYNAMO_ENDPOINT"))
    return resource.Table(os.environ["TABLE_NAME"])


def handler(event, context):
    try:
        claims = claims_from_event(event)
    except AuthError as err:
        return _response(err.status_code, {"error": str(err)})

    try:
        customer = customers.get_customer_by_sub(_table(), claims.get("sub"))
        if customer is None:
            return _response(404, {"error": "customer profile not found"})
        payload = to_public(customer)
        assert_no_internal_leak(payload, "GET /auth/me")  # belt-and-braces over to_public
        return _response(200, payload)
    except Exception as err:  # noqa: BLE001 — catch-all mirrors local-issuer
        return _response(500, {"error": str(err)})

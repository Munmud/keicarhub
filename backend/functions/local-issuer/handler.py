"""LOCAL-ONLY mock token issuer (todo.md Step 6 — see docs/decisions/local-auth.md).

Issues HS256 JWTs with a Cognito ID-token claim shape so the rest of the app treats them
identically to real Cognito tokens. This function is Condition: IsLocal in infra/template.yaml
and is physically absent from prod deployments.
"""

import json
import os
import uuid
from datetime import datetime, timezone

import jwt

TOKEN_TTL_SECONDS = 3600
DEFAULT_ISSUER = "https://cognito-idp.ap-northeast-1.amazonaws.com/local-mock-pool"
DEFAULT_AUDIENCE = "local-client"


class _HttpError(Exception):
    def __init__(self, status_code, message):
        super().__init__(message)
        self.status_code = status_code


def _parse_body(event):
    body = (event or {}).get("body")
    if body is None:
        body = "{}"
    if isinstance(body, str):
        try:
            body = json.loads(body)
        except json.JSONDecodeError as err:
            raise _HttpError(400, "request body must be valid JSON") from err
    if (
        not isinstance(body, dict)
        or not isinstance(body.get("email"), str)
        or "@" not in body["email"]
    ):
        raise _HttpError(400, "email is required")
    return body


def _response(status_code, payload):
    return {
        "statusCode": status_code,
        "headers": {"content-type": "application/json"},
        "body": json.dumps(payload),
    }


def handler(event, context):
    try:
        body = _parse_body(event)
        secret = os.environ.get("LOCAL_JWT_SECRET") or "local-dev-only-secret"
        now = int(datetime.now(timezone.utc).timestamp())
        groups = body.get("groups") if isinstance(body.get("groups"), list) else ["customers"]

        token = jwt.encode(
            {
                "token_use": "id",
                "email": body["email"],
                "cognito:username": body["email"],
                "cognito:groups": groups,
                "sub": str(uuid.uuid4()),
                "iss": os.environ.get("TOKEN_ISSUER") or DEFAULT_ISSUER,
                "aud": os.environ.get("TOKEN_AUDIENCE") or DEFAULT_AUDIENCE,
                "iat": now,
                "exp": now + TOKEN_TTL_SECONDS,
            },
            secret,
            algorithm="HS256",
        )
        return _response(200, {"token": token})
    except _HttpError as err:
        return _response(err.status_code, {"error": str(err)})
    except Exception as err:  # noqa: BLE001 — mirror the Node handler's catch-all
        return _response(500, {"error": str(err)})

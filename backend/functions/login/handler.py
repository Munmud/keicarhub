"""Customer login — POST /auth/login (todo.md Step 23).

AUTH_MODE=local (Phase 1): NO credential verification (docs/decisions/local-auth.md) —
the customer is looked up by (lowercased) email and an HS256 ID-token-shaped JWT is
minted via the auth layer: sub = the row's cognito_sub (customer_id fallback for
pre-Section-C rows), groups=["customers"], 1h TTL. Local-mode staff tokens come from
the local-issuer instead (it mints arbitrary groups).
AUTH_MODE=cognito (Phase 2): USER_PASSWORD_AUTH against the pool; the pool's IdToken
is passed through and the row is linked to the token's real sub (lazy upsert).

Response contract: 200 {"token", "expires_in", "customer"}; 401 generic
"invalid email or password" (never leaks whether the email exists).
"""

import importlib.util
import json
import os
from pathlib import Path

import boto3
import jwt as pyjwt
from botocore.exceptions import ClientError
from pydantic import ValidationError as PydanticValidationError

from auth.tokens import DEFAULT_AUDIENCE, DEFAULT_ISSUER, DEFAULT_LOCAL_SECRET, TOKEN_TTL_SECONDS, issue_token
from db import customers
from db.client import create_resource
from db.errors import ValidationError
from db.serialize import to_public

# Colocated pydantic contracts, loaded under a UNIQUE module name — resolves both
# in Lambda (flat /var/task) and under pytest's importlib-mode sibling loads.
_MODELS_SPEC = importlib.util.spec_from_file_location(
    "keicarhub_login_models", str(Path(__file__).resolve().parent / "models.py")
)
models = importlib.util.module_from_spec(_MODELS_SPEC)
_MODELS_SPEC.loader.exec_module(models)


def _format_validation_error(err):
    parts = []
    for error in err.errors():
        loc = ".".join(str(piece) for piece in error["loc"])
        parts.append(f"{loc}: {error['msg']}")
    return "; ".join(parts)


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
    if not isinstance(body, dict):
        raise _HttpError(400, "request body must be a JSON object")
    return body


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


def _cognito_client():
    return boto3.client("cognito-idp", region_name=os.environ.get("AWS_REGION") or "ap-northeast-1")


def _initiate_auth_cognito(email, password):
    try:
        result = _cognito_client().initiate_auth(
            ClientId=os.environ["COGNITO_CLIENT_ID"],
            AuthFlow="USER_PASSWORD_AUTH",
            AuthParameters={"USERNAME": email, "PASSWORD": password},
        )
    except ClientError as err:
        code = err.response["Error"]["Code"]
        if code in ("NotAuthorizedException", "UserNotFoundException", "UserNotConfirmedException",
                    "InvalidPasswordException", "PasswordResetRequiredException"):
            raise _HttpError(401, "invalid email or password") from err
        raise
    return result["AuthenticationResult"]


def _login_local(table, email):
    customer = customers.get_customer_by_email(table, email)
    if customer is None:
        raise _HttpError(401, "invalid email or password")
    sub = customer.get("cognito_sub") or customer["customer_id"]
    token = issue_token(
        sub,
        customer["email"],
        ["customers"],
        issuer=os.environ.get("TOKEN_ISSUER") or DEFAULT_ISSUER,
        audience=os.environ.get("TOKEN_AUDIENCE") or DEFAULT_AUDIENCE,
        secret=os.environ.get("LOCAL_JWT_SECRET") or DEFAULT_LOCAL_SECRET,
    )
    return {"token": token, "expires_in": TOKEN_TTL_SECONDS, "customer": to_public(customer)}


def _login_cognito(table, email, password):
    password = password if isinstance(password, str) else ""
    if not password:
        raise _HttpError(401, "invalid email or password")
    result = _initiate_auth_cognito(email, password)
    id_token = result["IdToken"]
    # Signature is verified downstream (authorizer / auth layer) — here we only
    # need the sub/email to link the row.
    claims = pyjwt.decode(id_token, options={"verify_signature": False})
    customer = customers.get_customer_by_email(table, email)
    if customer is None:
        # Lazy provisioning for pool users whose row is missing (e.g. confirmed
        # out-of-band); mirror of signup's public shape.
        customer = customers.create_customer(
            table,
            {"email": email, "name": claims.get("name") or email.split("@")[0], "cognito_sub": claims["sub"]},
        )
    elif customer.get("cognito_sub") != claims["sub"]:
        customer = customers.update_customer(table, customer["customer_id"], {"cognito_sub": claims["sub"]})
    return {"token": id_token, "expires_in": result.get("ExpiresIn", 3600), "customer": to_public(customer)}


def handler(event, context):
    try:
        body = _parse_body(event)
        request = models.LoginRequest.model_validate(body)
        email = str(request.email or "").strip().lower()
        if not email:
            raise _HttpError(400, "email is required")
        table = _table()
        if os.environ.get("AUTH_MODE", "local") == "cognito":
            payload = _login_cognito(table, email, request.password)
        else:
            payload = _login_local(table, email)
        response = models.LoginResponse.model_validate(payload)
        return _response(200, response.model_dump(mode="json"))
    except _HttpError as err:
        return _response(err.status_code, {"error": str(err)})
    except PydanticValidationError as err:
        return _response(400, {"error": _format_validation_error(err)})
    except ValidationError as err:
        return _response(400, {"error": str(err)})
    except Exception as err:  # noqa: BLE001 — catch-all mirrors local-issuer
        return _response(500, {"error": str(err)})

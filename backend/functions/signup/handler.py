"""Customer signup — POST /auth/signup (todo.md Step 22).

AUTH_MODE=local (Phase 1): mock identity (docs/decisions/local-auth.md) — a customer
row is created with a GENERATED cognito_sub and the password is ignored entirely.
AUTH_MODE=cognito (Phase 2): the pool's SignUp is called FIRST (its sub only becomes
known after confirmation; login links the real sub on first sign-in), then the same
row is created with a placeholder sub.

Response contract (public — auction/sourcing terms must never appear here):
201 {"customer": ...} on success; 400 {"error": ...} for bad/duplicate input.
"""

import json
import os
import uuid

import boto3
from botocore.exceptions import ClientError

from db import customers
from db.client import create_resource
from db.errors import ValidationError
from db.serialize import to_public


class _HttpError(Exception):
    """Expected, mapped to a status code below — never a 500."""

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


def _sign_up_cognito(email, password, name, phone):
    attributes = [{"Name": "email", "Value": email}, {"Name": "name", "Value": name}]
    if phone:
        attributes.append({"Name": "phone_number", "Value": str(phone)})
    try:
        _cognito_client().sign_up(
            ClientId=os.environ["COGNITO_CLIENT_ID"],
            Username=email,
            Password=password,
            UserAttributes=attributes,
        )
    except ClientError as err:
        code = err.response["Error"]["Code"]
        if code in ("UsernameExistsException", "InvalidPasswordException", "InvalidParameterException"):
            raise _HttpError(400, err.response["Error"].get("Message") or code) from err
        raise  # unexpected — surface as 500 via the catch-all


def handler(event, context):
    try:
        body = _parse_body(event)
        if os.environ.get("AUTH_MODE", "local") == "cognito":
            password = body.get("password")
            if not isinstance(password, str) or len(password) < 6:
                raise _HttpError(400, "password is required (at least 6 characters)")
            _sign_up_cognito(
                str(body.get("email") or "").lower(),
                password,
                str(body.get("name") or ""),
                body.get("phone"),
            )
        item = customers.create_customer(
            _table(),
            {
                "email": body.get("email"),
                "name": body.get("name"),
                "phone": body.get("phone"),
                "cognito_sub": str(uuid.uuid4()),  # placeholder until first login links the real sub
            },
        )
        return _response(201, to_public(item))
    except _HttpError as err:
        return _response(err.status_code, {"error": str(err)})
    except ValidationError as err:
        return _response(400, {"error": str(err)})
    except Exception as err:  # noqa: BLE001 — catch-all mirrors local-issuer
        return _response(500, {"error": str(err)})

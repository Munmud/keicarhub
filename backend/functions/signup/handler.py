"""Customer signup — POST /auth/signup (todo.md Step 22).

AUTH_MODE=local (Phase 1): mock identity (docs/decisions/local-auth.md) — a customer
row is created with a GENERATED cognito_sub and the password is ignored entirely.
AUTH_MODE=cognito (Phase 2): the pool's SignUp is called FIRST (its sub only becomes
known after confirmation; login links the real sub on first sign-in), then the same
row is created with a placeholder sub.

Response contract (public — auction/sourcing terms must never appear here):
201 {"customer": ...} on success; 400 {"error": ...} for bad/duplicate input.
"""

import importlib.util
import json
import os
import uuid
from pathlib import Path

import boto3
from botocore.exceptions import ClientError
from pydantic import ValidationError as PydanticValidationError

from db import customers
from db.client import create_resource
from db.errors import ValidationError
from db.serialize import to_public

# Colocated pydantic contracts, loaded under a UNIQUE module name — resolves both
# in Lambda (flat /var/task) and under pytest's importlib-mode sibling loads.
_MODELS_SPEC = importlib.util.spec_from_file_location(
    "keicarhub_signup_models", str(Path(__file__).resolve().parent / "models.py")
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
        request = models.SignupRequest.model_validate(body)  # types only — business rules stay in the db layer
        if os.environ.get("AUTH_MODE", "local") == "cognito":
            password = request.password
            if not isinstance(password, str) or len(password) < 6:
                raise _HttpError(400, "password is required (at least 6 characters)")
            _sign_up_cognito(
                str(request.email or "").lower(),
                password,
                str(request.name or ""),
                request.phone,
            )
        item = customers.create_customer(
            _table(),
            {
                "email": request.email,
                "name": request.name,
                "phone": request.phone,
                "cognito_sub": str(uuid.uuid4()),  # placeholder until first login links the real sub
            },
        )
        return _response(201, models.CustomerPublic.model_validate(to_public(item)).model_dump(mode="json"))
    except _HttpError as err:
        return _response(err.status_code, {"error": str(err)})
    except PydanticValidationError as err:
        return _response(400, {"error": _format_validation_error(err)})
    except ValidationError as err:
        return _response(400, {"error": str(err)})
    except Exception as err:  # noqa: BLE001 — catch-all mirrors local-issuer
        return _response(500, {"error": str(err)})

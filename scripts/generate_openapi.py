#!/usr/bin/env python
"""Generate docs/openapi.yaml — the tested API contract
(docs/decisions/api-contracts-pydantic-openapi.md).

The spec is DERIVED from the same pydantic models the handlers validate with, and
the route list mirrors infra/template.yaml — both enforced by
backend/tests/test_openapi.py (freshness + route parity + $ref resolution).
Run after any models/route change, then commit the diff:

    backend\\.venv\\Scripts\\python.exe scripts\\generate_openapi.py

View the result at https://editor.swagger.io (File > Import file). There is no
swagger UI page in the app by decision — see the ADR.
"""

import copy
import importlib.util
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]

# models.py files import pure db-layer modules (catalog, listings constants).
sys.path.insert(0, str(ROOT / "backend" / "layers" / "db" / "python"))

_REF = "#/components/schemas/{model}"


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, str(path))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _schema(model):
    """model_json_schema with nested $defs lifted to #/components/schemas — every
    submodel (e.g. LoginResponse -> CustomerPublic) is registered as its own
    component, so the refs resolve (test_openapi enforces this)."""
    schema = model.model_json_schema(ref_template=_REF)
    schema.pop("$defs", None)
    schema.pop("title", None)
    return schema


def _response(description, schema=None):
    body = {"description": description}
    if schema:
        # deepcopy: shared dicts (_ERROR, model $refs) must not become YAML anchors/aliases
        body["content"] = {"application/json": {"schema": copy.deepcopy(schema)}}
    return body


_ERROR = {"$ref": "#/components/schemas/Error"}


def build_spec():
    signup = _load("keicarhub_signup_models", ROOT / "backend/functions/signup/models.py")
    login = _load("keicarhub_login_models", ROOT / "backend/functions/login/models.py")
    me = _load("keicarhub_me_models", ROOT / "backend/functions/me/models.py")
    listings = _load("keicarhub_public_listings_models", ROOT / "backend/functions/public-listings/models.py")
    admin = _load("keicarhub_admin_listings_models", ROOT / "backend/functions/admin-listings/models.py")

    listings_query_params = [
        {
            "name": "type",
            "in": "query",
            "required": False,
            "description": "Customer-facing alias of listing_type. In Stock / Pre-Order only — "
            "auction/sourcing vocabulary never appears in the public API.",
            "schema": {"type": "string", "enum": ["IN_STOCK", "PRE_ORDER"]},
        },
        {
            "name": "model",
            "in": "query",
            "required": False,
            "description": "Exact canonical model name (docs/study/vehicle-catalog.md).",
            "schema": {"type": "string"},
        },
        {
            "name": "limit",
            "in": "query",
            "required": False,
            "description": "Cap the number of items returned.",
            "schema": {"type": "integer", "minimum": 1},
        },
    ]

    listing_id_param = {
        "name": "id", "in": "path", "required": True,
        "schema": {"type": "string"}, "description": "listing_id",
    }

    return {
        "openapi": "3.1.0",
        "info": {
            "title": "keicarhub.com API",
            "version": "1.0.0",
            "description": (
                "Public + auth surface of the keicarhub marketplace SPA. Contract tests:\n"
                "backend/tests/test_openapi.py keeps this file fresh against the pydantic models\n"
                "the handlers validate with, and in parity with infra/template.yaml routes.\n"
                "Customers only ever see In Stock / Pre-Order — auction/sourcing terms are\n"
                "internal-only (AGENTS.md rule 3)."
            ),
        },
        "servers": [
            {"url": "http://localhost:3000", "description": "sam local (Phase 1 — scripts/start-local-api.ps1)"},
            {"url": "https://REPLACE-ME.execute-api.ap-northeast-1.amazonaws.com", "description": "prod (Phase 2)"},
        ],
        "tags": [
            {"name": "system", "description": "Liveness/smoke endpoints."},
            {"name": "auth", "description": "Customer identity (local mock in Phase 1, Cognito in Phase 2)."},
            {"name": "listings", "description": "Public vehicle listings (images via short-lived presigned S3 URLs)."},
            {"name": "admin", "description": "Staff-only listings management. Internal auction/sourcing fields live HERE ONLY — never in public APIs (AGENTS.md rule 3). Requires the staff group."},
            {"name": "local-only", "description": "Exists only in local dev (Condition: IsLocal) — absent from prod."},
        ],
        "paths": {
            "/hello": {
                "get": {
                    "tags": ["system"],
                    "summary": "Smoke check",
                    "operationId": "hello",
                    "responses": {"200": _response("Static hello payload with the request id.", {
                        "type": "object",
                        "properties": {"message": {"type": "string"}, "requestId": {"type": "string"}},
                    })},
                }
            },
            "/health": {
                "get": {
                    "tags": ["system"],
                    "summary": "Readiness probe (hits the table)",
                    "operationId": "health",
                    "responses": {"200": _response("Table reachable + item count.", {
                        "type": "object",
                        "properties": {
                            "status": {"type": "string"},
                            "table": {"type": "string"},
                            "itemCount": {"type": "integer"},
                        },
                    })},
                }
            },
            "/local-auth/token": {
                "post": {
                    "tags": ["local-only"],
                    "summary": "LOCAL-ONLY mock JWT issuer (docs/decisions/local-auth.md)",
                    "description": "Mints an HS256 ID-token-shaped JWT with ARBITRARY groups for local "
                    "dev (staff simulation). Condition: IsLocal — physically absent from prod "
                    "deployments; never call from app code shipped to customers.",
                    "operationId": "localAuthToken",
                    "requestBody": {
                        "required": True,
                        "content": {"application/json": {"schema": {
                            "type": "object",
                            "required": ["email"],
                            "properties": {
                                "email": {"type": "string", "description": "Any string containing '@'."},
                                "groups": {"type": "array", "items": {"type": "string"},
                                           "description": "Defaults to ['customers']."},
                            },
                        }}},
                    },
                    "responses": {
                        "200": _response("Issued token.", {
                            "type": "object",
                            "properties": {"token": {"type": "string"}},
                        }),
                        "400": _response("Missing/invalid email.", _ERROR),
                    },
                }
            },
            "/auth/signup": {
                "post": {
                    "tags": ["auth"],
                    "summary": "Create a customer account",
                    "operationId": "signup",
                    "requestBody": {
                        "required": True,
                        "content": {"application/json": {"schema": {"$ref": "#/components/schemas/SignupRequest"}}},
                    },
                    "responses": {
                        "201": _response("The created customer (public shape).",
                                         {"$ref": "#/components/schemas/CustomerPublic"}),
                        "400": _response("Invalid/duplicate input.", _ERROR),
                    },
                }
            },
            "/auth/login": {
                "post": {
                    "tags": ["auth"],
                    "summary": "Log in (local mode: email only; cognito mode: email+password)",
                    "operationId": "login",
                    "requestBody": {
                        "required": True,
                        "content": {"application/json": {"schema": {"$ref": "#/components/schemas/LoginRequest"}}},
                    },
                    "responses": {
                        "200": _response("Token + the customer (public shape).",
                                         {"$ref": "#/components/schemas/LoginResponse"}),
                        "400": _response("Missing email / malformed body.", _ERROR),
                        "401": _response("Invalid credentials (generic — never leaks existence).", _ERROR),
                    },
                }
            },
            "/auth/me": {
                "get": {
                    "tags": ["auth"],
                    "summary": "The current customer's profile",
                    "operationId": "me",
                    "security": [{"bearerAuth": []}],
                    "responses": {
                        "200": _response("The linked customer (public shape).",
                                         {"$ref": "#/components/schemas/CustomerPublic"}),
                        "401": _response("Missing/invalid token.", _ERROR),
                        "404": _response("Valid token but no linked customer row.", _ERROR),
                    },
                }
            },
            "/listings": {
                "get": {
                    "tags": ["listings"],
                    "summary": "Browse public listings",
                    "operationId": "listListings",
                    "parameters": listings_query_params,
                    "responses": {
                        "200": _response("Newest-first listings; images are short-lived presigned S3 URLs.",
                                         {"$ref": "#/components/schemas/ListingsResponse"}),
                        "400": _response("Bad query parameter.", _ERROR),
                    },
                }
            },
            "/listings/{id}": {
                "get": {
                    "tags": ["listings"],
                    "summary": "One public listing",
                    "operationId": "getListing",
                    "parameters": [{
                        "name": "id", "in": "path", "required": True,
                        "schema": {"type": "string"}, "description": "listing_id",
                    }],
                    "responses": {
                        "200": _response("The listing (archived listings 404 — they don't exist publicly).",
                                         {"$ref": "#/components/schemas/ListingPublic"}),
                        "404": _response("Unknown listing id.", _ERROR),
                    },
                }
            },
            "/admin/listings": {
                "post": {
                    "tags": ["admin"],
                    "summary": "Create a listing (staff)",
                    "operationId": "adminCreateListing",
                    "security": [{"bearerAuth": []}],
                    "description": "STAFF ONLY (JwtAuth requires the staff group; the handler re-checks). "
                                   "Internal auction/sourcing fields are accepted AND echoed here by "
                                   "design — AGENTS.md rule 3.",
                    "requestBody": {
                        "required": True,
                        "content": {"application/json": {"schema": {"$ref": "#/components/schemas/AdminListingCreate"}}},
                    },
                    "responses": {
                        "201": _response("The created listing — staff view, internal fields included.",
                                         {"$ref": "#/components/schemas/AdminListing"}),
                        "400": _response("Invalid input (unknown model, bad listing_type, unknown internal_* field).", _ERROR),
                        "401": _response("Missing/invalid token.", _ERROR),
                        "403": _response("Token lacks the staff group.", _ERROR),
                    },
                }
            },
            "/admin/listings/{id}": {
                "put": {
                    "tags": ["admin"],
                    "summary": "Patch a listing — public and/or internal_* fields (staff)",
                    "operationId": "adminUpdateListing",
                    "security": [{"bearerAuth": []}],
                    "description": "STAFF ONLY. Public fields go to db.listings, internal_* to db.sourcing. "
                                   "internal_sourcing_status is NOT patchable here — it moves only via its "
                                   "dedicated transitions (WON/LOST gating).",
                    "parameters": [listing_id_param],
                    "requestBody": {
                        "required": True,
                        "content": {"application/json": {"schema": {"$ref": "#/components/schemas/AdminListingUpdate"}}},
                    },
                    "responses": {
                        "200": _response("The merged staff view.", {"$ref": "#/components/schemas/AdminListing"}),
                        "400": _response("Invalid patch.", _ERROR),
                        "401": _response("Missing/invalid token.", _ERROR),
                        "403": _response("Token lacks the staff group.", _ERROR),
                        "404": _response("Unknown listing id.", _ERROR),
                    },
                },
                "delete": {
                    "tags": ["admin"],
                    "summary": "Archive (soft delete) a listing (staff)",
                    "operationId": "adminArchiveListing",
                    "security": [{"bearerAuth": []}],
                    "description": "STAFF ONLY. Sets status=ARCHIVED — the row survives for audit/history "
                                   "and disappears from public views.",
                    "parameters": [listing_id_param],
                    "responses": {
                        "200": _response("The archived listing — staff view.", {"$ref": "#/components/schemas/AdminListing"}),
                        "401": _response("Missing/invalid token.", _ERROR),
                        "403": _response("Token lacks the staff group.", _ERROR),
                        "404": _response("Unknown listing id.", _ERROR),
                    },
                },
            },
            "/admin/listings/{id}/media": {
                "post": {
                    "tags": ["admin"],
                    "summary": "Presigned S3 upload URL; the key is attached immediately (staff)",
                    "operationId": "adminUploadListingMedia",
                    "security": [{"bearerAuth": []}],
                    "description": "STAFF ONLY. The browser PUTs the file straight to S3 with the returned "
                                   "URL (15-min SigV4) — no binary passes through the Lambda. The object "
                                   "key is attached to the listing at issuance time.",
                    "parameters": [listing_id_param],
                    "requestBody": {
                        "required": True,
                        "content": {"application/json": {"schema": {"$ref": "#/components/schemas/MediaUploadRequest"}}},
                    },
                    "responses": {
                        "201": _response("Object key + presigned PUT URL.",
                                         {"$ref": "#/components/schemas/MediaUploadResponse"}),
                        "400": _response("Invalid kind/content_type/filename.", _ERROR),
                        "401": _response("Missing/invalid token.", _ERROR),
                        "403": _response("Token lacks the staff group.", _ERROR),
                        "404": _response("Unknown listing id.", _ERROR),
                    },
                }
            },
        },
        "components": {
            "securitySchemes": {
                "bearerAuth": {
                    "type": "http",
                    "scheme": "bearer",
                    "bearerFormat": "JWT",
                    "description": "Cognito ID token (prod) / local mock token (Phase 1) — "
                    "verified by the JwtAuth Lambda authorizer.",
                }
            },
            "schemas": {
                "Error": {
                    "type": "object",
                    "properties": {"error": {"type": "string"}},
                    "required": ["error"],
                },
                "SignupRequest": _schema(signup.SignupRequest),
                "LoginRequest": _schema(login.LoginRequest),
                "CustomerPublic": _schema(me.CustomerPublic),
                "LoginResponse": _schema(login.LoginResponse),
                "ListingPublic": _schema(listings.ListingPublic),
                "ListingsResponse": _schema(listings.ListingsResponse),
                "AdminListingCreate": _schema(admin.AdminListingCreate),
                "AdminListingUpdate": _schema(admin.AdminListingUpdate),
                "AdminListing": _schema(admin.AdminListing),
                "MediaUploadRequest": _schema(admin.MediaUploadRequest),
                "MediaUploadResponse": _schema(admin.MediaUploadResponse),
            },
        },
    }


def build_spec_text():
    return yaml.safe_dump(build_spec(), sort_keys=False, allow_unicode=True, width=100)


def main():
    target = ROOT / "docs" / "openapi.yaml"
    text = build_spec_text()
    target.write_text(text, encoding="utf-8", newline="\n")
    print(f"wrote {target} ({len(text)} chars)")


if __name__ == "__main__":
    main()



"""Pydantic contracts for signup (docs/decisions/api-contracts-pydantic-openapi.md).

Deliberately loose: business validation (email format, name required, duplicates)
lives in the db layer so the messages stay exactly as tested — this model only
types/documents the request shape. password matters in AUTH_MODE=cognito only
(the handler enforces its minimum length).
"""

from typing import Optional

from pydantic import BaseModel, ConfigDict


class SignupRequest(BaseModel):
    model_config = ConfigDict(extra="ignore")

    email: Optional[str] = None
    name: Optional[str] = None
    phone: Optional[str] = None
    password: Optional[str] = None


class CustomerPublic(BaseModel):
    """201 response body = to_public(customer); extra=allow keeps the db layer the
    source of truth (duplicated from login/me on purpose — functions are
    self-contained deployment units)."""

    model_config = ConfigDict(extra="allow")

    customer_id: Optional[str] = None
    email: Optional[str] = None
    name: Optional[str] = None
    phone: Optional[str] = None
    cognito_sub: Optional[str] = None
    created_at: Optional[str] = None
    updated_at: Optional[str] = None

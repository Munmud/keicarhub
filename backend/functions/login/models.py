"""Pydantic contracts for login/me (docs/decisions/api-contracts-pydantic-openapi.md).

email is deliberately Optional here: the handler keeps its own exact
"email is required" 400 and the generic 401s — the model types/documents the shape.
"""

from typing import List, Optional

from pydantic import BaseModel, ConfigDict


class LoginRequest(BaseModel):
    model_config = ConfigDict(extra="ignore")

    email: Optional[str] = None
    password: Optional[str] = None  # AUTH_MODE=cognito only — ignored locally by design


class CustomerPublic(BaseModel):
    """to_public(customer) shape; extra=allow keeps the db layer the source of truth."""

    model_config = ConfigDict(extra="allow")

    customer_id: Optional[str] = None
    email: Optional[str] = None
    name: Optional[str] = None
    phone: Optional[str] = None
    cognito_sub: Optional[str] = None
    created_at: Optional[str] = None
    updated_at: Optional[str] = None


class LoginResponse(BaseModel):
    token: str
    expires_in: int
    customer: CustomerPublic

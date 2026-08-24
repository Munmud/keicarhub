"""Pydantic contract for GET /auth/me (docs/decisions/api-contracts-pydantic-openapi.md).

Same CustomerPublic shape login documents — duplicated (not shared) on purpose:
functions are self-contained deployment units and cross-function imports would
couple CodeUris. extra=allow keeps to_public(customer) the source of truth.
"""

from typing import Optional

from pydantic import BaseModel, ConfigDict


class CustomerPublic(BaseModel):
    model_config = ConfigDict(extra="allow")

    customer_id: Optional[str] = None
    email: Optional[str] = None
    name: Optional[str] = None
    phone: Optional[str] = None
    cognito_sub: Optional[str] = None
    created_at: Optional[str] = None
    updated_at: Optional[str] = None

"""Pydantic contracts for the public listings API (docs/decisions/api-contracts-pydantic-openapi.md).

Import-light BY DESIGN: only pydantic + pure db-layer modules (catalog, listings
constants) — no boto3, no env reads — so handler tests and scripts/generate_openapi.py
can load this file from anywhere.
"""

from typing import List, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator

from db import catalog
from db.listings import LISTING_TYPES


class ListingsQuery(BaseModel):
    """GET /listings query string. The customer-facing parameter is ?type=; the
    public field name stays listing_type (no auction/sourcing vocabulary)."""

    model_config = ConfigDict(extra="ignore", populate_by_name=True)

    listing_type: Optional[str] = Field(default=None, validation_alias="type")
    model: Optional[str] = None
    limit: Optional[int] = Field(default=None, ge=1)

    @field_validator("listing_type", "model", "limit", mode="before")
    @classmethod
    def _blank_means_absent(cls, value):
        # ?type= / ?model= / ?limit= with an empty value = no filter (never a 400)
        return None if value == "" else value

    @field_validator("listing_type")
    @classmethod
    def _known_listing_type(cls, value):
        if value is not None and value not in LISTING_TYPES:
            raise ValueError(f"listing_type must be one of: {' | '.join(LISTING_TYPES)}")
        return value

    @field_validator("model")
    @classmethod
    def _in_catalog(cls, value):
        if value is not None and not catalog.is_known_model(value):
            raise ValueError(
                f"model '{value}' is not in the canonical catalog (docs/study/vehicle-catalog.md)"
            )
        return value


class ListingPublic(BaseModel):
    """One public listing (db.listings' to_public shape — internal_*/storage keys
    are already stripped upstream). extra=allow: the db layer's public shape stays
    the source of truth; declared fields document it and Decimal-proof the numbers."""

    model_config = ConfigDict(extra="allow")

    listing_id: str
    model: str
    listing_type: str
    estimated_total_price_yen: int
    status: Optional[str] = None
    vehicle_class: Optional[str] = None
    model_year: Optional[str] = None
    mileage_km: Optional[int] = None
    color: Optional[str] = None
    transmission: Optional[str] = None
    photos: Optional[List[str]] = None  # bare S3 keys in, presigned URLs out (handler resolves)
    condition_report_image: Optional[str] = None
    condition_grade: Optional[str] = None
    created_at: Optional[str] = None
    updated_at: Optional[str] = None


class ListingsResponse(BaseModel):
    items: List[ListingPublic]
    count: int

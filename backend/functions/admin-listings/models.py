"""Pydantic contracts for the staff-only admin listings API (todo.md Steps 32-35).

Import-light by design (docs/decisions/api-contracts-pydantic-openapi.md):
pydantic + PURE db-layer constants only — no boto3, no handlers. Mirrored into
docs/openapi.yaml by scripts/generate_openapi.py (freshness is test-enforced).

AUCTION/SOURCING VOCABULARY IS INTENTIONAL HERE: this is the internal staff API
(AGENTS.md rule 3). Never reuse these models for a public route.
"""

from typing import List, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from db.sourcing import SOURCING_FIELDS

# Upload allowlist (Step 35): value = key suffix — S3 does no MIME sniffing, so
# the extension is derived from the validated content type, never the filename.
MEDIA_CONTENT_TYPES = {
    "image/jpeg": ".jpg",
    "image/png": ".png",
    "image/webp": ".webp",
    "application/pdf": ".pdf",
}


def _reject_unknown_internal_fields(data):
    """extra=\"allow\" would let a typo silently land in DynamoDB as a mystery
    attribute — an internal_* key db/sourcing.py does not own is a 400 instead."""
    if isinstance(data, dict):
        bad = sorted(k for k in data if k.startswith("internal_") and k not in SOURCING_FIELDS)
        if bad:
            raise ValueError(f"unknown internal_* field(s): {', '.join(bad)}")
    return data


class AdminListingCreate(BaseModel):
    # extra="allow": the full public field set (UPDATABLE_PUBLIC_FIELDS in
    # db/listings.py) rides through untouched; db.listings enforces the
    # required/type/catalog/status rules (single source of truth).
    model_config = ConfigDict(extra="allow")

    model: str = Field(min_length=1)
    listing_type: str = Field(min_length=1)
    estimated_total_price_yen: int = Field(ge=0)

    _check_internal_fields = model_validator(mode="before")(_reject_unknown_internal_fields)


class AdminListingUpdate(BaseModel):
    # Everything optional (a PATCH-shaped PUT); ownership of each half is enforced
    # by the layers themselves: db.listings refuses internal_*, db.sourcing
    # refuses non-internal_* — the handler just routes by prefix.
    model_config = ConfigDict(extra="allow")

    _check_internal_fields = model_validator(mode="before")(_reject_unknown_internal_fields)


class AdminListing(BaseModel):
    """Staff view = full item minus DynamoDB storage keys; internals INCLUDED.
    extra=\"allow\" tolerates fields this model doesn't name yet; commonly used
    numerics are declared so Decimal read-backs become JSON numbers deterministically
    (the handler's encoder is belt-and-braces for the undeclared rest)."""

    model_config = ConfigDict(extra="allow")

    listing_id: str
    model: str
    vehicle_class: str
    listing_type: str
    status: str
    estimated_total_price_yen: int

    mileage_km: Optional[int] = None
    photos: Optional[List[str]] = None
    condition_report_image: Optional[str] = None

    internal_sourcing_status: Optional[str] = None
    internal_auction_site: Optional[str] = None
    internal_lot_no: Optional[str] = None
    internal_target_bid_yen: Optional[int] = None
    internal_bid_fee_yen: Optional[int] = None
    internal_wholesale_price_yen: Optional[int] = None
    internal_recycling_fee_yen: Optional[int] = None
    internal_transportation_fee_yen: Optional[int] = None
    internal_sourcing_notes: Optional[str] = None


class MediaUploadRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    kind: str
    filename: Optional[str] = None
    content_type: str

    @field_validator("kind")
    @classmethod
    def _known_kind(cls, value):
        if value not in ("photo", "condition_report"):
            raise ValueError("kind must be one of: photo | condition_report")
        return value

    @field_validator("content_type")
    @classmethod
    def _known_content_type(cls, value):
        if value not in MEDIA_CONTENT_TYPES:
            raise ValueError(
                "content_type must be one of: " + ", ".join(sorted(MEDIA_CONTENT_TYPES))
            )
        return value

    @model_validator(mode="after")
    def _photo_needs_a_filename(self):
        if self.kind == "photo" and not (self.filename or "").strip():
            raise ValueError("filename is required when kind is photo")
        return self


class MediaUploadResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    key: str
    upload_url: str
    expires_in: int

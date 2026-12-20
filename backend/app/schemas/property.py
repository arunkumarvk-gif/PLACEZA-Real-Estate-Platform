"""Property listing, search, and comparison schemas with strict disclosure separation."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

PropertyCategory = Literal["residential", "commercial"]
TransactionType = Literal["sale", "rent"]
FurnishingType = Literal["unfurnished", "semi_furnished", "furnished"]
ListingStatus = Literal["active", "under_review", "inactive", "archived"]


class PropertyImageOut(BaseModel):
    id: int
    image_url: str
    caption: str | None = None
    is_primary: bool


class PropertyCreateRequest(BaseModel):
    title: str = Field(..., min_length=5, max_length=180)
    description: str = Field(..., min_length=10, max_length=4000)
    property_category: PropertyCategory
    property_type: str = Field(..., min_length=2, max_length=50)
    transaction_type: TransactionType
    locality: str = Field(..., min_length=2, max_length=100)
    city: str = Field(default="Bengaluru", min_length=2, max_length=80)
    landmark: str | None = Field(default=None, max_length=160)
    full_address: str = Field(..., min_length=5, max_length=300)
    owner_contact_note: str | None = Field(default=None, max_length=300)
    viewing_instructions: str | None = Field(default=None, max_length=300)
    price: int = Field(..., gt=0)
    security_deposit: int | None = Field(default=None, ge=0)
    bedrooms: int | None = Field(default=None, ge=0, le=20)
    bathrooms: int | None = Field(default=None, ge=0, le=20)
    area_sqft: int = Field(..., gt=50, le=500000)
    furnishing: FurnishingType = "semi_furnished"
    amenities: list[str] = Field(default_factory=list)
    managed_by_broker_id: int | None = None
    image_urls: list[str] = Field(default_factory=list)


class PropertyUpdateRequest(BaseModel):
    title: str | None = Field(default=None, min_length=5, max_length=180)
    description: str | None = Field(default=None, min_length=10, max_length=4000)
    property_category: PropertyCategory | None = None
    property_type: str | None = Field(default=None, min_length=2, max_length=50)
    transaction_type: TransactionType | None = None
    locality: str | None = Field(default=None, min_length=2, max_length=100)
    landmark: str | None = Field(default=None, max_length=160)
    full_address: str | None = Field(default=None, min_length=5, max_length=300)
    owner_contact_note: str | None = Field(default=None, max_length=300)
    viewing_instructions: str | None = Field(default=None, max_length=300)
    price: int | None = Field(default=None, gt=0)
    security_deposit: int | None = Field(default=None, ge=0)
    bedrooms: int | None = Field(default=None, ge=0, le=20)
    bathrooms: int | None = Field(default=None, ge=0, le=20)
    area_sqft: int | None = Field(default=None, gt=50, le=500000)
    furnishing: FurnishingType | None = None
    amenities: list[str] | None = None
    listing_status: ListingStatus | None = None


class PropertyPublicOut(BaseModel):
    """Property representation safe for public/unapproved viewing (restricted fields masked)."""

    id: int
    owner_id: int
    managed_by_broker_id: int | None = None
    title: str
    description: str
    property_category: str
    property_type: str
    transaction_type: str
    locality: str
    city: str
    landmark: str | None = None
    price: int
    security_deposit: int | None = None
    bedrooms: int | None = None
    bathrooms: int | None = None
    area_sqft: int
    furnishing: str
    amenities: list[str]
    listing_status: str
    verification_status: str
    is_sample_data: bool
    sample_notice: str | None = None
    images: list[PropertyImageOut] = Field(default_factory=list)
    disclosure_status: str = "restricted_pending_seller_approval"
    restricted_fields_unlocked: list[str] = Field(default_factory=list)
    full_address: str | None = None
    owner_contact_note: str | None = None
    viewing_instructions: str | None = None
    created_at: datetime
    updated_at: datetime


class CompareRequest(BaseModel):
    property_ids: list[int] = Field(..., min_length=2, max_length=4)


class CompareResponse(BaseModel):
    properties: list[PropertyPublicOut]
    price_range: dict[str, int]
    area_range: dict[str, int]
    price_per_sqft: dict[int, float]

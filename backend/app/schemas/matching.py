"""Schemas for natural-language requirements, matches, seller approvals, and disclosures."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

from app.schemas.property import PropertyPublicOut

SellerDecision = Literal["accepted", "rejected", "clarification_requested"]


class RequirementCreateRequest(BaseModel):
    raw_text: str = Field(..., min_length=10, max_length=2000)
    mandatory_fields: list[str] | None = None
    preferred_localities: list[str] | None = None


class RequirementCriteriaOut(BaseModel):
    property_category: str | None = None
    property_type: str | None = None
    transaction_type: str | None = None
    locality: str | None = None
    preferred_localities: list[str] = Field(default_factory=list)
    city: str = "Bengaluru"
    min_budget: int | None = None
    max_budget: int | None = None
    bedrooms: int | None = None
    min_area_sqft: int | None = None
    furnishing: str | None = None
    preferences: list[str] = Field(default_factory=list)
    mandatory_fields: list[str] = Field(default_factory=list)
    missing_fields: list[str] = Field(default_factory=list)


class SellerResponseOut(BaseModel):
    id: int
    match_id: int
    revision_number: int | None = None
    responder_id: int
    decision: str
    notes: str | None = None
    clarification_prompt: str | None = None
    approved_fields: list[str] = Field(default_factory=list)
    responded_at: datetime


class DisclosureOut(BaseModel):
    id: int
    match_id: int
    revision_number: int | None = None
    property_id: int
    customer_id: int | None = None
    approved_by_user_id: int | None = None
    is_disclosed: bool
    approved_fields: list[str] = Field(default_factory=list)
    disclaimer: str
    approved_at: datetime | None = None
    revoked_at: datetime | None = None


class PropertyMatchOut(BaseModel):
    id: int
    requirement_id: int
    revision_number: int
    property_id: int
    match_type: Literal["exact", "close"]
    score: float
    explanation: str
    matched_criteria: list[str]
    mismatched_criteria: list[str]
    status: str
    property: PropertyPublicOut
    disclosure: DisclosureOut | None = None
    responses: list[SellerResponseOut] = Field(default_factory=list)
    customer_alias: str | None = None
    requirement_summary: str | None = None
    created_at: datetime


class RequirementOut(BaseModel):
    id: int
    customer_id: int
    current_revision_number: int
    raw_text: str
    status: str
    clarification_questions: list[str] = Field(default_factory=list)
    ai_summary: str | None = None
    criteria: RequirementCriteriaOut | None = None
    matches: list[PropertyMatchOut] = Field(default_factory=list)
    created_at: datetime


class SellerDecisionRequest(BaseModel):
    decision: SellerDecision
    notes: str | None = Field(default=None, max_length=1500)
    clarification_prompt: str | None = Field(default=None, max_length=1000)
    approved_fields: list[str] = Field(
        default_factory=lambda: [
            "full_address",
            "owner_contact_note",
            "viewing_instructions",
        ]
    )


class CustomerClarificationRequest(BaseModel):
    additional_details: str = Field(..., min_length=3, max_length=1000)
    preferred_localities: list[str] | None = None

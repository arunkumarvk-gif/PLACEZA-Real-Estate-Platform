"""Schemas for enquiries, document centre, AI assistant, and admin monitoring."""

from datetime import datetime
from typing import Any, Literal, Union

from pydantic import BaseModel, Field


class EnquiryCreateRequest(BaseModel):
    property_id: int
    match_id: int | None = None
    subject: str = Field(..., min_length=3, max_length=200)
    message: str = Field(..., min_length=5, max_length=2000)


class EnquiryReplyRequest(BaseModel):
    status: Literal["in_progress", "clarification_sent", "resolved", "closed"] = "in_progress"
    reply_text: str = Field(..., min_length=2, max_length=2000)


class _EnquiryFields(BaseModel):
    id: int
    property_id: int
    property_title: str | None = None
    match_id: int | None = None
    assigned_to_user_id: int | None = None
    subject: str
    message: str
    status: str
    reply_text: str | None = None
    created_at: datetime
    updated_at: datetime


class EnquiryOut(_EnquiryFields):
    customer_id: int
    customer_name: str | None = None


class EnquirySellerOut(_EnquiryFields):
    """Seller-safe enquiry view with no buyer identity fields."""


EnquiryResponse = Union[EnquiryOut, EnquirySellerOut]


class DocumentOut(BaseModel):
    id: int
    owner_id: int
    property_id: int | None = None
    original_filename: str
    content_type: str
    file_size_bytes: int
    extracted_text_preview: str
    ai_summary: str | None = None
    flags: list[str] = Field(default_factory=list)
    disclaimer: str
    created_at: datetime


class AICoordinatorRequest(BaseModel):
    task_type: Literal[
        "match_requirements",
        "verify_listing",
        "analyze_price",
        "summarize_document",
        "summarize_enquiries",
        "assistant_chat",
    ]
    message: str | None = Field(default=None, max_length=3000)
    property_id: int | None = None
    document_id: int | None = None


class AICoordinatorResponse(BaseModel):
    agent_name: str
    task_type: str
    provider: str
    model_name: str | None = None
    status: str
    result: dict[str, Any]
    disclaimer: str | None = None
    error_message: str | None = None


class AuditLogOut(BaseModel):
    id: int
    actor_user_id: int | None = None
    actor_role: str | None = None
    action: str
    resource_type: str
    resource_id: str | None = None
    details: dict[str, Any]
    status: str
    created_at: datetime


class AIActivityLogOut(BaseModel):
    id: int
    user_id: int | None = None
    agent_name: str
    task_type: str
    provider: str
    model_name: str | None = None
    status: str
    input_summary: str
    output_summary: str
    error_message: str | None = None
    latency_ms: int | None = None
    created_at: datetime

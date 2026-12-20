"""Authentication, registration, and user profile schemas."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field, field_validator
from app.core.validators import normalize_indian_mobile, normalize_name

UserRole = Literal["buyer", "seller", "tenant", "landlord", "broker", "admin"]
PublicRegisterRole = Literal["buyer", "seller", "tenant", "landlord", "broker"]


class RegisterRequest(BaseModel):
    full_name: str = Field(..., min_length=2, max_length=120)
    email: str = Field(..., min_length=5, max_length=255)
    phone: str | None = Field(default=None, max_length=30)
    password: str = Field(..., min_length=8, max_length=128)
    role: PublicRegisterRole = "buyer"
    city: str = Field(default="Bengaluru", min_length=2, max_length=80)

    @field_validator("full_name")
    @classmethod
    def validate_full_name(cls, value: str) -> str:
        return normalize_name(value)

    @field_validator("phone")
    @classmethod
    def validate_phone(cls, value: str | None) -> str | None:
        return normalize_indian_mobile(value)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        cleaned = value.strip().lower()
        if "@" not in cleaned or "." not in cleaned.split("@")[-1]:
            raise ValueError("Please provide a valid email address.")
        return cleaned


class LoginRequest(BaseModel):
    email: str = Field(..., min_length=5, max_length=255)
    password: str = Field(..., min_length=1, max_length=128)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        return value.strip().lower()


class UserProfileResponse(BaseModel):
    id: int
    full_name: str
    email: str
    phone: str | None = None
    role: UserRole
    city: str
    is_active: bool
    created_at: datetime


class UserProfileUpdate(BaseModel):
    full_name: str | None = Field(default=None, min_length=2, max_length=120)
    phone: str | None = Field(default=None, max_length=30)
    city: str | None = Field(default=None, min_length=2, max_length=80)

    @field_validator("full_name")
    @classmethod
    def validate_full_name(cls, value: str | None) -> str | None:
        return normalize_name(value) if value is not None else None

    @field_validator("phone")
    @classmethod
    def validate_phone(cls, value: str | None) -> str | None:
        return normalize_indian_mobile(value)


class AuthTokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserProfileResponse


class AdminUserUpdateRequest(BaseModel):
    role: UserRole | None = None
    is_active: bool | None = None

"""SQLAlchemy ORM models for PLACEZA tables and demo seed tracking."""

from datetime import datetime, timezone

from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.database import Base


def utcnow() -> datetime:
    """Return timezone-aware UTC timestamp."""
    return datetime.now(timezone.utc)


class TimestampMixin:
    """Reusable created_at / updated_at timestamp columns."""

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utcnow,
        nullable=False,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utcnow,
        onupdate=utcnow,
        nullable=False,
    )


class User(TimestampMixin, Base):
    """1. users — Registered platform users across all six roles."""

    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    full_name: Mapped[str] = mapped_column(String(120), nullable=False)
    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False, index=True)
    phone: Mapped[str | None] = mapped_column(String(30), nullable=True)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[str] = mapped_column(String(30), nullable=False, index=True)
    city: Mapped[str] = mapped_column(String(80), default="Bengaluru", nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    token_version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)

    owned_properties: Mapped[list["Property"]] = relationship(
        back_populates="owner",
        foreign_keys="Property.owner_id",
    )
    brokered_properties: Mapped[list["Property"]] = relationship(
        back_populates="broker",
        foreign_keys="Property.managed_by_broker_id",
    )
    requirements: Mapped[list["Requirement"]] = relationship(back_populates="customer")
    notifications: Mapped[list["Notification"]] = relationship(
        back_populates="recipient",
        cascade="all, delete-orphan",
    )


class Property(TimestampMixin, Base):
    """2. properties — Bengaluru residential & commercial listings."""

    __tablename__ = "properties"
    __table_args__ = (
        Index("ix_properties_search", "property_category", "transaction_type", "locality", "price"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    owner_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False, index=True)
    managed_by_broker_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id"), nullable=True, index=True
    )

    title: Mapped[str] = mapped_column(String(180), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    property_category: Mapped[str] = mapped_column(String(30), nullable=False)  # residential | commercial
    property_type: Mapped[str] = mapped_column(String(50), nullable=False)  # apartment, villa, office, retail, etc.
    transaction_type: Mapped[str] = mapped_column(String(20), nullable=False)  # sale | rent

    locality: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    city: Mapped[str] = mapped_column(String(80), default="Bengaluru", nullable=False)
    landmark: Mapped[str | None] = mapped_column(String(160), nullable=True)

    # Restricted disclosure fields: NEVER returned to buyers/tenants before seller approval
    full_address: Mapped[str] = mapped_column(String(300), nullable=False)
    owner_contact_note: Mapped[str | None] = mapped_column(String(300), nullable=True)
    viewing_instructions: Mapped[str | None] = mapped_column(String(300), nullable=True)

    price: Mapped[int] = mapped_column(Integer, nullable=False, index=True)  # INR total (sale) or monthly (rent)
    security_deposit: Mapped[int | None] = mapped_column(Integer, nullable=True)
    bedrooms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    bathrooms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    area_sqft: Mapped[int] = mapped_column(Integer, nullable=False)
    furnishing: Mapped[str] = mapped_column(String(30), default="semi_furnished", nullable=False)
    amenities_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)

    listing_status: Mapped[str] = mapped_column(String(30), default="active", nullable=False, index=True)
    verification_status: Mapped[str] = mapped_column(
        String(40), default="unverified_sample", nullable=False
    )
    is_sample_data: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    owner: Mapped["User"] = relationship(back_populates="owned_properties", foreign_keys=[owner_id])
    broker: Mapped["User | None"] = relationship(
        back_populates="brokered_properties", foreign_keys=[managed_by_broker_id]
    )
    images: Mapped[list["PropertyImage"]] = relationship(
        back_populates="property", cascade="all, delete-orphan"
    )
    matches: Mapped[list["PropertyMatch"]] = relationship(back_populates="property")


class PropertyImage(TimestampMixin, Base):
    """3. property_images — Media associated with properties."""

    __tablename__ = "property_images"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    property_id: Mapped[int] = mapped_column(
        ForeignKey("properties.id", ondelete="CASCADE"), nullable=False, index=True
    )
    image_url: Mapped[str] = mapped_column(String(500), nullable=False)
    caption: Mapped[str | None] = mapped_column(String(200), nullable=True)
    is_primary: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_restricted: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    property: Mapped["Property"] = relationship(back_populates="images")


class DemoPropertySeed(Base):
    """Stable mapping between a fictional demo listing and its database property."""

    __tablename__ = "demo_property_seeds"

    seed_key: Mapped[str] = mapped_column(String(40), primary_key=True)
    property_id: Mapped[int] = mapped_column(
        ForeignKey("properties.id", ondelete="CASCADE"),
        unique=True,
        nullable=False,
        index=True,
    )

    property: Mapped["Property"] = relationship()


class Requirement(TimestampMixin, Base):
    """4. requirements — Natural-language property requirements submitted by buyers/tenants."""

    __tablename__ = "requirements"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    customer_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False, index=True)
    raw_text: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(40), default="open", nullable=False, index=True)
    clarification_questions_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)
    ai_summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    current_revision_number: Mapped[int] = mapped_column(Integer, default=1, nullable=False)

    customer: Mapped["User"] = relationship(back_populates="requirements")
    criteria: Mapped["RequirementCriteria | None"] = relationship(
        back_populates="requirement", uselist=False, cascade="all, delete-orphan"
    )
    revisions: Mapped[list["RequirementRevision"]] = relationship(
        back_populates="requirement",
        cascade="all, delete-orphan",
        order_by="RequirementRevision.revision_number",
    )
    matches: Mapped[list["PropertyMatch"]] = relationship(
        back_populates="requirement", cascade="all, delete-orphan"
    )


class RequirementCriteria(TimestampMixin, Base):
    """5. requirement_criteria — Structured criteria extracted from a customer requirement."""

    __tablename__ = "requirement_criteria"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    requirement_id: Mapped[int] = mapped_column(
        ForeignKey("requirements.id", ondelete="CASCADE"), unique=True, nullable=False
    )
    property_category: Mapped[str | None] = mapped_column(String(30), nullable=True)
    property_type: Mapped[str | None] = mapped_column(String(50), nullable=True)
    transaction_type: Mapped[str | None] = mapped_column(String(20), nullable=True)
    locality: Mapped[str | None] = mapped_column(String(100), nullable=True)
    preferred_localities_json: Mapped[str] = mapped_column(
        Text,
        default="[]",
        server_default="[]",
        nullable=False,
    )
    city: Mapped[str] = mapped_column(String(80), default="Bengaluru", nullable=False)
    min_budget: Mapped[int | None] = mapped_column(Integer, nullable=True)
    max_budget: Mapped[int | None] = mapped_column(Integer, nullable=True)
    bedrooms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    min_area_sqft: Mapped[int | None] = mapped_column(Integer, nullable=True)
    furnishing: Mapped[str | None] = mapped_column(String(30), nullable=True)
    preferences_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)
    mandatory_fields_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)
    missing_fields_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)

    requirement: Mapped["Requirement"] = relationship(back_populates="criteria")


class RequirementRevision(TimestampMixin, Base):
    """Immutable requirement text and structured criteria snapshot."""

    __tablename__ = "requirement_revisions"
    __table_args__ = (
        UniqueConstraint(
            "requirement_id",
            "revision_number",
            name="uq_requirement_revision_number",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    requirement_id: Mapped[int] = mapped_column(
        ForeignKey("requirements.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    revision_number: Mapped[int] = mapped_column(Integer, nullable=False)
    raw_text: Mapped[str] = mapped_column(Text, nullable=False)
    criteria_snapshot_json: Mapped[str] = mapped_column(Text, nullable=False)
    ai_summary: Mapped[str | None] = mapped_column(Text, nullable=True)

    requirement: Mapped["Requirement"] = relationship(back_populates="revisions")
    matches: Mapped[list["PropertyMatch"]] = relationship(
        back_populates="revision",
        cascade="all, delete-orphan",
    )


class PropertyMatch(TimestampMixin, Base):
    """6. property_matches — Exact and close matches connecting a requirement to a property."""

    __tablename__ = "property_matches"
    __table_args__ = (
        UniqueConstraint("revision_id", "property_id", name="uq_match_revision_prop"),
        Index("ix_matches_req_type_score", "requirement_id", "match_type", "score"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    requirement_id: Mapped[int] = mapped_column(
        ForeignKey("requirements.id", ondelete="CASCADE"), nullable=False, index=True
    )
    revision_id: Mapped[int] = mapped_column(
        ForeignKey("requirement_revisions.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    property_id: Mapped[int] = mapped_column(
        ForeignKey("properties.id", ondelete="CASCADE"), nullable=False, index=True
    )
    match_type: Mapped[str] = mapped_column(String(20), nullable=False)  # exact | close
    score: Mapped[float] = mapped_column(Float, nullable=False)
    explanation: Mapped[str] = mapped_column(Text, nullable=False)
    matched_criteria_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)
    mismatched_criteria_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)
    status: Mapped[str] = mapped_column(
        String(40), default="pending_seller", nullable=False, index=True
    )  # pending_seller | accepted | rejected | clarification_requested | superseded

    requirement: Mapped["Requirement"] = relationship(back_populates="matches")
    revision: Mapped["RequirementRevision"] = relationship(back_populates="matches")
    property: Mapped["Property"] = relationship(back_populates="matches")
    responses: Mapped[list["SellerResponse"]] = relationship(
        back_populates="match", cascade="all, delete-orphan"
    )
    disclosure: Mapped["DisclosureRecord | None"] = relationship(
        back_populates="match", uselist=False, cascade="all, delete-orphan"
    )


class SellerResponse(TimestampMixin, Base):
    """7. seller_responses — Immutable history of seller/landlord/broker match decisions."""

    __tablename__ = "seller_responses"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    match_id: Mapped[int] = mapped_column(
        ForeignKey("property_matches.id", ondelete="CASCADE"), nullable=False, index=True
    )
    responder_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False, index=True)
    decision: Mapped[str] = mapped_column(String(40), nullable=False)  # accepted | rejected | clarification_requested
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    clarification_prompt: Mapped[str | None] = mapped_column(Text, nullable=True)
    approved_fields_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)
    responded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    match: Mapped["PropertyMatch"] = relationship(back_populates="responses")
    responder: Mapped["User"] = relationship()


class DisclosureRecord(TimestampMixin, Base):
    """8. disclosure_records — Backend-enforced gate controlling restricted property sharing."""

    __tablename__ = "disclosure_records"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    match_id: Mapped[int] = mapped_column(
        ForeignKey("property_matches.id", ondelete="CASCADE"), unique=True, nullable=False
    )
    property_id: Mapped[int] = mapped_column(ForeignKey("properties.id"), nullable=False, index=True)
    customer_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False, index=True)
    approved_by_user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)

    is_disclosed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False, index=True)
    approved_fields_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)
    disclaimer: Mapped[str] = mapped_column(
        Text,
        default="Seller approval authorizes viewing of selected details only and is not proof of legal ownership or verification.",
        nullable=False,
    )
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    match: Mapped["PropertyMatch"] = relationship(back_populates="disclosure")


class Enquiry(TimestampMixin, Base):
    """9. enquiries — Customer enquiries linked to properties and optional matches."""

    __tablename__ = "enquiries"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    property_id: Mapped[int] = mapped_column(ForeignKey("properties.id"), nullable=False, index=True)
    match_id: Mapped[int | None] = mapped_column(ForeignKey("property_matches.id"), nullable=True)
    customer_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False, index=True)
    assigned_to_user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True, index=True)
    subject: Mapped[str] = mapped_column(String(200), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(40), default="open", nullable=False, index=True)
    reply_text: Mapped[str | None] = mapped_column(Text, nullable=True)

    property: Mapped["Property"] = relationship()
    customer: Mapped["User"] = relationship(foreign_keys=[customer_id])
    assigned_to: Mapped["User | None"] = relationship(foreign_keys=[assigned_to_user_id])


class Document(TimestampMixin, Base):
    """10. documents — Uploaded property documents stored outside public frontend folders."""

    __tablename__ = "documents"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    owner_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False, index=True)
    property_id: Mapped[int | None] = mapped_column(ForeignKey("properties.id"), nullable=True, index=True)
    original_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    stored_filename: Mapped[str] = mapped_column(String(255), unique=True, nullable=False)
    file_path: Mapped[str] = mapped_column(String(500), nullable=False)
    content_type: Mapped[str] = mapped_column(String(120), nullable=False)
    file_size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    extracted_text: Mapped[str] = mapped_column(Text, default="", nullable=False)
    ai_summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    flags_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)
    disclaimer: Mapped[str] = mapped_column(
        Text,
        default="Automated text summary only. Not a legal verification or proof of document authenticity.",
        nullable=False,
    )


class AIActivityLog(TimestampMixin, Base):
    """11. ai_activity_logs — Telemetry for Central AI Coordinator & all six agents."""

    __tablename__ = "ai_activity_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True, index=True)
    agent_name: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    task_type: Mapped[str] = mapped_column(String(80), nullable=False)
    provider: Mapped[str] = mapped_column(String(40), nullable=False)  # gemini | deterministic_fallback
    model_name: Mapped[str | None] = mapped_column(String(80), nullable=True)
    status: Mapped[str] = mapped_column(String(30), nullable=False)  # success | fallback | error
    input_summary: Mapped[str] = mapped_column(Text, nullable=False)
    output_summary: Mapped[str] = mapped_column(Text, nullable=False)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    latency_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)


class AuditLog(TimestampMixin, Base):
    """12. audit_logs — Security, approval, disclosure, and administrative audit trail."""

    __tablename__ = "audit_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    actor_user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True, index=True)
    actor_role: Mapped[str | None] = mapped_column(String(30), nullable=True)
    action: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    resource_type: Mapped[str] = mapped_column(String(60), nullable=False)
    resource_id: Mapped[str | None] = mapped_column(String(60), nullable=True)
    details_json: Mapped[str] = mapped_column(Text, default="{}", nullable=False)
    status: Mapped[str] = mapped_column(String(30), default="success", nullable=False)


class Notification(Base):
    """Persistent recipient-scoped workflow notifications."""

    __tablename__ = "notifications"
    __table_args__ = (
        UniqueConstraint(
            "recipient_id",
            "event_key",
            name="uq_notification_recipient_event",
        ),
        Index(
            "ix_notifications_recipient_read_created",
            "recipient_id",
            "read_at",
            "created_at",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    recipient_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    notification_type: Mapped[str] = mapped_column(String(80), nullable=False)
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    related_entity_type: Mapped[str | None] = mapped_column(String(40), nullable=True)
    related_entity_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    event_key: Mapped[str] = mapped_column(String(200), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utcnow,
        nullable=False,
    )
    read_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    recipient: Mapped["User"] = relationship(back_populates="notifications")

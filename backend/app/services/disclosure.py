"""Backend-enforced property disclosure filtering and approval helpers."""

import json

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.db.models import (
    DisclosureRecord,
    Property,
    PropertyMatch,
    Requirement,
    RequirementRevision,
    SellerResponse,
    User,
)
from app.schemas.property import PropertyImageOut, PropertyPublicOut
from app.services.auth_deps import can_manage_property

SAMPLE_DATA_NOTICE = (
    "Fictional sample Bengaluru listing for academic demonstration only — "
    "not a real or legally verified property. Associated images are AI-generated "
    "illustrations, not photographs of the property."
)

ALLOWED_DISCLOSURE_FIELDS = {
    "full_address",
    "owner_contact_note",
    "viewing_instructions",
}


def _safe_json_list(raw: str | None) -> list[str]:
    if not raw:
        return []
    try:
        parsed = json.loads(raw)
        return [str(item) for item in parsed] if isinstance(parsed, list) else []
    except json.JSONDecodeError:
        return []


def _has_current_revision(match: PropertyMatch) -> bool:
    return (
        match.revision is not None
        and match.requirement is not None
        and match.revision.requirement_id == match.requirement_id
        and match.revision.revision_number
        == match.requirement.current_revision_number
    )


def _latest_response_is_acceptance(
    db: Session,
    match: PropertyMatch,
    record: DisclosureRecord,
) -> bool:
    response = db.scalar(
        select(SellerResponse)
        .where(SellerResponse.match_id == match.id)
        .order_by(SellerResponse.responded_at.desc(), SellerResponse.id.desc())
        .limit(1)
    )
    return (
        response is not None
        and response.decision == "accepted"
        and response.responder_id == record.approved_by_user_id
        and match.requirement is not None
        and record.customer_id == match.requirement.customer_id
    )


def _find_approved_disclosure_for_user(
    db: Session,
    property_id: int,
    user_id: int,
    specific_match: PropertyMatch | None = None,
) -> tuple[DisclosureRecord | None, str]:
    """Return approved DisclosureRecord for the user/match if strictly permitted."""
    if specific_match is not None:
        if specific_match.property_id != property_id:
            return None, "restricted_match_property_mismatch"
        if (
            specific_match.requirement is None
            or specific_match.requirement.customer_id != user_id
        ):
            return None, "restricted_match_customer_mismatch"
        if not _has_current_revision(specific_match):
            return None, "restricted_superseded"
        if specific_match.status == "rejected":
            return None, "rejected_by_seller"
        if specific_match.status == "clarification_requested":
            return None, "clarification_requested"
        if specific_match.status != "accepted":
            return None, "restricted_pending_seller_approval"

        record = db.scalar(
            select(DisclosureRecord).where(
                DisclosureRecord.match_id == specific_match.id,
                DisclosureRecord.property_id == property_id,
                DisclosureRecord.customer_id == user_id,
                DisclosureRecord.is_disclosed.is_(True),
                DisclosureRecord.revoked_at.is_(None),
            )
        )
        if (
            record is not None
            and _latest_response_is_acceptance(db, specific_match, record)
        ):
            return record, "seller_approved"
        return None, "restricted_pending_seller_approval"

    stmt = (
        select(DisclosureRecord)
        .join(PropertyMatch, PropertyMatch.id == DisclosureRecord.match_id)
        .join(Requirement, Requirement.id == PropertyMatch.requirement_id)
        .join(RequirementRevision, RequirementRevision.id == PropertyMatch.revision_id)
        .where(
            DisclosureRecord.property_id == property_id,
            DisclosureRecord.customer_id == user_id,
            DisclosureRecord.is_disclosed.is_(True),
            DisclosureRecord.revoked_at.is_(None),
            PropertyMatch.property_id == property_id,
            Requirement.customer_id == user_id,
            PropertyMatch.status == "accepted",
            RequirementRevision.requirement_id == Requirement.id,
            RequirementRevision.revision_number == Requirement.current_revision_number,
        )
        .options(
            joinedload(DisclosureRecord.match).joinedload(PropertyMatch.revision),
            joinedload(DisclosureRecord.match).joinedload(PropertyMatch.requirement),
        )
        .order_by(DisclosureRecord.approved_at.desc())
    )
    records = db.scalars(stmt).unique().all()
    for record in records:
        if (
            record.match is not None
            and _has_current_revision(record.match)
            and _latest_response_is_acceptance(db, record.match, record)
        ):
            return record, "seller_approved"
    return None, "restricted_pending_seller_approval"


def serialize_property_for_user(
    db: Session,
    prop: Property,
    current_user: User | None,
    specific_match: PropertyMatch | None = None,
) -> PropertyPublicOut:
    """Serialize a property while strictly enforcing backend disclosure controls."""
    full_address: str | None = None
    owner_contact_note: str | None = None
    viewing_instructions: str | None = None
    unlocked_fields: list[str] = []
    disclosure_status = "restricted_pending_seller_approval"

    if current_user is not None and can_manage_property(current_user, prop):
        disclosure_status = "owner_or_authorized_manager"
        unlocked_fields = sorted(ALLOWED_DISCLOSURE_FIELDS)
        full_address = prop.full_address
        owner_contact_note = prop.owner_contact_note
        viewing_instructions = prop.viewing_instructions
    elif current_user is not None:
        if prop.listing_status != "active":
            disclosure_status = "restricted_inactive_listing"
            record = None
        else:
            record, disclosure_status = _find_approved_disclosure_for_user(
                db, prop.id, current_user.id, specific_match=specific_match
            )
        if record is not None:
            approved = [
                f
                for f in _safe_json_list(record.approved_fields_json)
                if f in ALLOWED_DISCLOSURE_FIELDS
            ]
            unlocked_fields = approved
            if "full_address" in approved:
                full_address = prop.full_address
            if "owner_contact_note" in approved:
                owner_contact_note = prop.owner_contact_note
            if "viewing_instructions" in approved:
                viewing_instructions = prop.viewing_instructions

    visible_images = [
        PropertyImageOut(
            id=img.id,
            image_url=img.image_url,
            caption=img.caption,
            is_primary=img.is_primary,
        )
        for img in prop.images
        if not img.is_restricted
        or disclosure_status in {"owner_or_authorized_manager", "seller_approved"}
    ]

    return PropertyPublicOut(
        id=prop.id,
        owner_id=prop.owner_id,
        managed_by_broker_id=prop.managed_by_broker_id,
        title=prop.title,
        description=prop.description,
        property_category=prop.property_category,
        property_type=prop.property_type,
        transaction_type=prop.transaction_type,
        locality=prop.locality,
        city=prop.city,
        landmark=prop.landmark,
        price=prop.price,
        security_deposit=prop.security_deposit,
        bedrooms=prop.bedrooms,
        bathrooms=prop.bathrooms,
        area_sqft=prop.area_sqft,
        furnishing=prop.furnishing,
        amenities=_safe_json_list(prop.amenities_json),
        listing_status=prop.listing_status,
        verification_status=prop.verification_status,
        is_sample_data=prop.is_sample_data,
        sample_notice=SAMPLE_DATA_NOTICE if prop.is_sample_data else None,
        images=visible_images,
        disclosure_status=disclosure_status,
        restricted_fields_unlocked=unlocked_fields,
        full_address=full_address,
        owner_contact_note=owner_contact_note,
        viewing_instructions=viewing_instructions,
        created_at=prop.created_at,
        updated_at=prop.updated_at,
    )

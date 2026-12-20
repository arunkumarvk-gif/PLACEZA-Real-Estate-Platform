"""Customer enquiry submission and seller/broker reply management routes."""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.db.database import get_db
from app.db.models import Enquiry, Property, PropertyMatch, User
from app.schemas.operations import (
    EnquiryCreateRequest,
    EnquiryOut,
    EnquiryReplyRequest,
    EnquiryResponse,
    EnquirySellerOut,
)
from app.services.audit import record_audit_log
from app.services.auth_deps import can_manage_property, get_current_user
from app.services.privacy import redact_personal_information

router = APIRouter(prefix="/enquiries", tags=["enquiries"])
_SELLER_ROLES = {"seller", "landlord", "broker"}


def _buyer_known_values(enq: Enquiry) -> list[str]:
    if enq.customer is None:
        return []
    known_values = [enq.customer.email or "", enq.customer.phone or ""]
    known_values.extend(enq.customer.full_name.partition("(")[0].split())
    return known_values


def _to_enquiry_out(enq: Enquiry, viewer: User) -> EnquiryResponse:
    shared_fields = {
        "id": enq.id,
        "property_id": enq.property_id,
        "property_title": enq.property.title if enq.property else None,
        "match_id": enq.match_id,
        "assigned_to_user_id": enq.assigned_to_user_id,
        "status": enq.status,
        "reply_text": enq.reply_text,
        "created_at": enq.created_at,
        "updated_at": enq.updated_at,
    }

    if viewer.role in _SELLER_ROLES:
        known_values = _buyer_known_values(enq)
        return EnquirySellerOut(
            **shared_fields,
            subject=redact_personal_information(
                enq.subject,
                known_values=known_values,
            )
            or "",
            message=redact_personal_information(
                enq.message,
                known_values=known_values,
            )
            or "",
        )

    customer_label = None
    if enq.customer is not None:
        first_name = enq.customer.full_name.split()[0]
        customer_label = f"{first_name} ({enq.customer.role})"
    return EnquiryOut(
        **shared_fields,
        customer_id=enq.customer_id,
        customer_name=customer_label,
        subject=enq.subject,
        message=enq.message,
    )


@router.get("", response_model=list[EnquiryResponse])
def list_enquiries(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[EnquiryResponse]:
    """List enquiries relevant to the authenticated user."""
    stmt = (
        select(Enquiry)
        .options(joinedload(Enquiry.property), joinedload(Enquiry.customer))
        .order_by(Enquiry.created_at.desc())
    )
    if current_user.role in {"buyer", "tenant"}:
        stmt = stmt.where(Enquiry.customer_id == current_user.id)
    elif current_user.role in _SELLER_ROLES:
        stmt = stmt.join(Property, Property.id == Enquiry.property_id).where(
            (Property.owner_id == current_user.id)
            | (Property.managed_by_broker_id == current_user.id)
            | (Enquiry.customer_id == current_user.id)
        )
    elif current_user.role != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You are not authorized to access enquiries.",
        )

    rows = db.scalars(stmt).unique().all()
    return [_to_enquiry_out(enquiry, current_user) for enquiry in rows]


@router.post("", response_model=EnquiryResponse, status_code=status.HTTP_201_CREATED)
def create_enquiry(
    payload: EnquiryCreateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> EnquiryResponse:
    """Submit an enquiry on an active listing (without leaking private contact details)."""
    prop = db.get(Property, payload.property_id)
    if prop is None or prop.listing_status != "active":
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Active property not found.")

    if payload.match_id is not None:
        match_row = db.scalar(
            select(PropertyMatch)
            .options(joinedload(PropertyMatch.requirement))
            .where(PropertyMatch.id == payload.match_id)
        )
        if match_row is None or match_row.property_id != prop.id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid match_id for the specified property.",
            )
        if (
            current_user.role != "admin"
            and match_row.requirement.customer_id != current_user.id
            and not can_manage_property(current_user, prop)
        ):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You are not authorized to reference this match.",
            )

    assigned_to = prop.managed_by_broker_id or prop.owner_id
    enquiry = Enquiry(
        property_id=prop.id,
        match_id=payload.match_id,
        customer_id=current_user.id,
        assigned_to_user_id=assigned_to,
        subject=payload.subject.strip(),
        message=payload.message.strip(),
        status="open",
    )
    db.add(enquiry)
    db.flush()

    record_audit_log(
        db,
        actor_user_id=current_user.id,
        actor_role=current_user.role,
        action="enquiry_created",
        resource_type="enquiry",
        resource_id=enquiry.id,
        details={"property_id": prop.id, "match_id": payload.match_id},
    )
    db.commit()

    refreshed = db.scalar(
        select(Enquiry)
        .options(joinedload(Enquiry.property), joinedload(Enquiry.customer))
        .where(Enquiry.id == enquiry.id)
    )
    assert refreshed is not None
    return _to_enquiry_out(refreshed, current_user)


@router.post("/{enquiry_id}/reply", response_model=EnquiryResponse)
def reply_to_enquiry(
    enquiry_id: int,
    payload: EnquiryReplyRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> EnquiryResponse:
    """Allow authorized property owner, broker, or admin to respond to an enquiry."""
    enquiry = db.scalar(
        select(Enquiry)
        .options(joinedload(Enquiry.property), joinedload(Enquiry.customer))
        .where(Enquiry.id == enquiry_id)
    )
    if enquiry is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Enquiry not found.")
    if not can_manage_property(current_user, enquiry.property):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You are not authorized to reply to this enquiry.",
        )

    enquiry.status = payload.status
    enquiry.reply_text = payload.reply_text.strip()

    record_audit_log(
        db,
        actor_user_id=current_user.id,
        actor_role=current_user.role,
        action="enquiry_replied",
        resource_type="enquiry",
        resource_id=enquiry.id,
        details={"status": enquiry.status},
    )
    db.commit()
    db.refresh(enquiry)
    return _to_enquiry_out(enquiry, current_user)

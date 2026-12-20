"""Seller/Landlord/Broker match decision routes (accept, reject, clarify)."""

from datetime import datetime, timezone
import json

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.api.requirements import serialize_match_response
from app.db.database import get_db
from app.db.models import DisclosureRecord, Property, PropertyMatch, Requirement, SellerResponse, User
from app.schemas.matching import PropertyMatchOut, SellerDecisionRequest, SellerResponseOut
from app.services.audit import record_audit_log
from app.services.auth_deps import can_manage_property, require_roles
from app.services.disclosure import ALLOWED_DISCLOSURE_FIELDS
from app.services.matching_engine import SUPERSEDED_MATCH_STATUS
from app.services.notifications import create_notification

router = APIRouter(prefix="/seller-responses", tags=["seller-responses"])


@router.post("/matches/{match_id}", response_model=PropertyMatchOut)
def submit_seller_decision(
    match_id: int,
    payload: SellerDecisionRequest,
    current_user: User = Depends(require_roles("seller", "landlord", "broker", "admin")),
    db: Session = Depends(get_db),
) -> PropertyMatchOut:
    """Record seller/landlord/broker decision and enforce disclosure state in backend."""
    match = (
        db.execute(
            select(PropertyMatch)
            .options(
                joinedload(PropertyMatch.property).joinedload(Property.images),
                joinedload(PropertyMatch.revision),
                joinedload(PropertyMatch.disclosure),
                joinedload(PropertyMatch.responses),
                joinedload(PropertyMatch.requirement).joinedload(Requirement.customer),
                joinedload(PropertyMatch.requirement).joinedload(Requirement.criteria),
            )
            .where(PropertyMatch.id == match_id)
        )
        .unique()
        .scalar_one_or_none()
    )
    if match is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Match not found.")

    if not can_manage_property(current_user, match.property):
        record_audit_log(
            db,
            actor_user_id=current_user.id,
            actor_role=current_user.role,
            action="unauthorized_seller_decision_attempt",
            resource_type="property_match",
            resource_id=match_id,
            status="denied",
        )
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You are not authorized to respond for this property.",
        )

    if (
        match.status == SUPERSEDED_MATCH_STATUS
        or match.revision.requirement_id != match.requirement_id
        or match.revision.revision_number
        != match.requirement.current_revision_number
    ):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This opportunity was superseded by updated buyer requirements.",
        )

    if payload.decision == "clarification_requested" and not (
        payload.clarification_prompt and payload.clarification_prompt.strip()
    ):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Please provide a clarification question when requesting clarification.",
        )

    sanitized_fields = [
        f for f in payload.approved_fields if f in ALLOWED_DISCLOSURE_FIELDS
    ]
    if payload.decision == "accepted" and not sanitized_fields:
        sanitized_fields = sorted(ALLOWED_DISCLOSURE_FIELDS)

    previous_status = match.status
    now = datetime.now(timezone.utc)
    response_row = SellerResponse(
        match_id=match.id,
        responder_id=current_user.id,
        decision=payload.decision,
        notes=payload.notes.strip() if payload.notes else None,
        clarification_prompt=(
            payload.clarification_prompt.strip() if payload.clarification_prompt else None
        ),
        approved_fields_json=json.dumps(sanitized_fields if payload.decision == "accepted" else []),
        responded_at=now,
    )
    db.add(response_row)

    # Update match status
    match.status = payload.decision

    # Enforce disclosure record strictly by decision
    disclosure = match.disclosure
    if disclosure is None:
        disclosure = DisclosureRecord(
            match_id=match.id,
            property_id=match.property_id,
            customer_id=match.requirement.customer_id,
            is_disclosed=False,
            approved_fields_json="[]",
        )
        db.add(disclosure)

    if payload.decision == "accepted":
        disclosure.approved_by_user_id = current_user.id
        disclosure.is_disclosed = True
        disclosure.approved_fields_json = json.dumps(sanitized_fields)
        disclosure.approved_at = now
        disclosure.revoked_at = None
        audit_action = "match_accepted_disclosure_enabled"
    elif payload.decision == "rejected":
        disclosure.is_disclosed = False
        disclosure.approved_fields_json = "[]"
        disclosure.revoked_at = now
        audit_action = "match_rejected_disclosure_blocked"
    else:
        # Clarification NEVER counts as approval
        disclosure.is_disclosed = False
        disclosure.approved_fields_json = "[]"
        audit_action = "match_clarification_requested_not_approved"

    record_audit_log(
        db,
        actor_user_id=current_user.id,
        actor_role=current_user.role,
        action=audit_action,
        resource_type="property_match",
        resource_id=match.id,
        details={
            "property_id": match.property_id,
            "decision": payload.decision,
            "approved_fields": sanitized_fields if payload.decision == "accepted" else [],
        },
    )
    db.flush()
    if previous_status != payload.decision:
        decision_labels = {
            "accepted": ("Seller accepted a matching opportunity", "A seller accepted one of your matching opportunities."),
            "rejected": ("Seller declined a matching opportunity", "A seller declined one of your matching opportunities."),
            "clarification_requested": (
                "Seller requested clarification",
                "A seller requested clarification about one of your matching opportunities.",
            ),
        }
        title, message = decision_labels[payload.decision]
        create_notification(
            db,
            recipient_id=match.requirement.customer_id,
            event_key=f"seller-response:{response_row.id}",
            notification_type=f"seller_{payload.decision}",
            title=title,
            message=message,
            related_entity_type="requirement",
            related_entity_id=match.requirement_id,
        )
    db.commit()

    refreshed = (
        db.execute(
            select(PropertyMatch)
            .options(
                joinedload(PropertyMatch.property).joinedload(Property.images),
                joinedload(PropertyMatch.revision),
                joinedload(PropertyMatch.disclosure),
                joinedload(PropertyMatch.responses),
                joinedload(PropertyMatch.requirement).joinedload(Requirement.customer),
                joinedload(PropertyMatch.requirement).joinedload(Requirement.criteria),
            )
            .where(PropertyMatch.id == match.id)
        )
        .unique()
        .scalar_one()
    )
    return serialize_match_response(
        db, refreshed, current_user, seller_view=True
    )


@router.get("/history", response_model=list[SellerResponseOut])
def response_history(
    current_user: User = Depends(require_roles("seller", "landlord", "broker", "admin")),
    db: Session = Depends(get_db),
) -> list[SellerResponseOut]:
    """Return historical decisions made by the current seller/landlord/broker (or all for admin)."""
    stmt = (
        select(SellerResponse)
        .options(
            joinedload(SellerResponse.match).joinedload(PropertyMatch.revision)
        )
        .order_by(SellerResponse.responded_at.desc())
    )
    if current_user.role != "admin":
        stmt = stmt.where(SellerResponse.responder_id == current_user.id)

    rows = db.scalars(stmt).all()
    out: list[SellerResponseOut] = []
    for r in rows:
        try:
            fields = json.loads(r.approved_fields_json)
        except json.JSONDecodeError:
            fields = []
        out.append(
            SellerResponseOut(
                id=r.id,
                match_id=r.match_id,
                revision_number=(
                    r.match.revision.revision_number
                    if r.match is not None and r.match.revision is not None
                    else None
                ),
                responder_id=r.responder_id,
                decision=r.decision,
                notes=r.notes,
                clarification_prompt=r.clarification_prompt,
                approved_fields=fields if isinstance(fields, list) else [],
                responded_at=r.responded_at,
            )
        )
    return out

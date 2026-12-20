"""Approval-controlled disclosure inspection and revocation routes."""

from datetime import datetime, timezone
import json

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.encoders import jsonable_encoder
from fastapi.responses import JSONResponse
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.db.database import get_db
from app.db.models import DisclosureRecord, PropertyMatch, User
from app.schemas.matching import DisclosureOut
from app.services.audit import record_audit_log
from app.services.auth_deps import can_manage_property, get_current_user

router = APIRouter(prefix="/disclosures", tags=["disclosures"])
SELLER_ROLES = {"seller", "landlord", "broker"}


def _to_disclosure_out(rec: DisclosureRecord, current_user: User) -> DisclosureOut:
    try:
        fields = json.loads(rec.approved_fields_json)
    except json.JSONDecodeError:
        fields = []
    return DisclosureOut(
        id=rec.id,
        match_id=rec.match_id,
        revision_number=(
            rec.match.revision.revision_number
            if rec.match is not None and rec.match.revision is not None
            else None
        ),
        property_id=rec.property_id,
        customer_id=None if current_user.role in SELLER_ROLES else rec.customer_id,
        approved_by_user_id=rec.approved_by_user_id,
        is_disclosed=rec.is_disclosed,
        approved_fields=fields if isinstance(fields, list) else [],
        disclaimer=rec.disclaimer,
        approved_at=rec.approved_at,
        revoked_at=rec.revoked_at,
    )


def _disclosure_response(rec: DisclosureRecord, current_user: User):
    result = _to_disclosure_out(rec, current_user)
    if current_user.role in SELLER_ROLES:
        return JSONResponse(
            content=jsonable_encoder(result, exclude={"customer_id"})
        )
    return result


def _disclosure_list_response(
    disclosures: list[DisclosureOut],
    current_user: User,
):
    if current_user.role in SELLER_ROLES:
        return JSONResponse(
            content=jsonable_encoder(disclosures, exclude={"customer_id"})
        )
    return disclosures


@router.get("", response_model=list[DisclosureOut])
def list_disclosures(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[DisclosureOut]:
    """List disclosure records visible to the authenticated user."""
    stmt = select(DisclosureRecord).options(
        joinedload(DisclosureRecord.match).joinedload(PropertyMatch.property),
        joinedload(DisclosureRecord.match).joinedload(PropertyMatch.revision),
    )
    records = db.scalars(stmt.order_by(DisclosureRecord.updated_at.desc())).unique().all()

    visible: list[DisclosureOut] = []
    for rec in records:
        if current_user.role == "admin":
            visible.append(_to_disclosure_out(rec, current_user))
        elif rec.customer_id == current_user.id:
            visible.append(_to_disclosure_out(rec, current_user))
        elif rec.match and can_manage_property(current_user, rec.match.property):
            visible.append(_to_disclosure_out(rec, current_user))
    if current_user.role in SELLER_ROLES:
        return _disclosure_list_response(visible, current_user)
    return visible


@router.get("/match/{match_id}", response_model=DisclosureOut)
def get_disclosure_for_match(
    match_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> DisclosureOut:
    rec = db.scalar(
        select(DisclosureRecord)
        .options(
            joinedload(DisclosureRecord.match).joinedload(PropertyMatch.property),
            joinedload(DisclosureRecord.match).joinedload(PropertyMatch.revision),
        )
        .where(DisclosureRecord.match_id == match_id)
    )
    if rec is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Disclosure record not found.")

    is_allowed = (
        current_user.role == "admin"
        or rec.customer_id == current_user.id
        or (rec.match is not None and can_manage_property(current_user, rec.match.property))
    )
    if not is_allowed:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied.")
    return _disclosure_response(rec, current_user)


@router.post("/match/{match_id}/revoke", response_model=DisclosureOut)
def revoke_disclosure(
    match_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> DisclosureOut:
    """Allow authorized seller/landlord/broker/admin to revoke previously granted disclosure."""
    rec = db.scalar(
        select(DisclosureRecord)
        .options(
            joinedload(DisclosureRecord.match).joinedload(PropertyMatch.property),
            joinedload(DisclosureRecord.match).joinedload(PropertyMatch.revision),
        )
        .where(DisclosureRecord.match_id == match_id)
    )
    if rec is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Disclosure record not found.")
    if rec.match is None or not can_manage_property(current_user, rec.match.property):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized to revoke disclosure.")

    rec.is_disclosed = False
    rec.approved_fields_json = "[]"
    rec.revoked_at = datetime.now(timezone.utc)
    rec.match.status = "rejected"

    record_audit_log(
        db,
        actor_user_id=current_user.id,
        actor_role=current_user.role,
        action="disclosure_revoked",
        resource_type="disclosure_record",
        resource_id=rec.id,
        details={"match_id": match_id, "property_id": rec.property_id},
    )
    db.commit()
    db.refresh(rec)
    return _disclosure_response(rec, current_user)

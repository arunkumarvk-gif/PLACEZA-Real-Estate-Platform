"""Administrator monitoring, user governance, listing review, and audit log routes."""

import json

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

from app.api.auth import _to_user_profile
from app.api.requirements import serialize_match
from app.db.database import get_db
from app.db.models import (
    AIActivityLog,
    AuditLog,
    DisclosureRecord,
    Enquiry,
    Property,
    PropertyMatch,
    Requirement,
    User,
)
from app.schemas.auth import AdminUserUpdateRequest, UserProfileResponse
from app.schemas.matching import PropertyMatchOut
from app.schemas.operations import AIActivityLogOut, AuditLogOut
from app.schemas.property import PropertyPublicOut
from app.services.audit import record_audit_log
from app.services.auth_deps import require_roles
from app.services.disclosure import serialize_property_for_user

router = APIRouter(prefix="/admin", tags=["admin"])


@router.get("/stats")
def admin_stats(
    _admin: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
) -> dict[str, int]:
    """Return platform-wide statistics for the Admin dashboard."""
    return {
        "total_users": db.scalar(select(func.count(User.id))) or 0,
        "total_properties": db.scalar(select(func.count(Property.id))) or 0,
        "active_properties": db.scalar(
            select(func.count(Property.id)).where(Property.listing_status == "active")
        )
        or 0,
        "total_requirements": db.scalar(select(func.count(Requirement.id))) or 0,
        "total_matches": db.scalar(select(func.count(PropertyMatch.id))) or 0,
        "approved_disclosures": db.scalar(
            select(func.count(DisclosureRecord.id)).where(DisclosureRecord.is_disclosed.is_(True))
        )
        or 0,
        "total_enquiries": db.scalar(select(func.count(Enquiry.id))) or 0,
        "ai_activity_count": db.scalar(select(func.count(AIActivityLog.id))) or 0,
        "audit_log_count": db.scalar(select(func.count(AuditLog.id))) or 0,
    }


@router.get("/users", response_model=list[UserProfileResponse])
def admin_list_users(
    _admin: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
) -> list[UserProfileResponse]:
    users = db.scalars(select(User).order_by(User.id.asc())).all()
    return [_to_user_profile(u) for u in users]


@router.patch("/users/{user_id}", response_model=UserProfileResponse)
def admin_update_user(
    user_id: int,
    payload: AdminUserUpdateRequest,
    admin: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
) -> UserProfileResponse:
    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found.")
    if user.id == admin.id:
        if payload.is_active is False:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Administrators cannot deactivate their own active account.",
            )
        if payload.role is not None and payload.role != "admin":
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Administrators cannot demote their own role.",
            )
    if payload.role is not None:
        user.role = payload.role
    if payload.is_active is not None:
        user.is_active = payload.is_active
        if not payload.is_active:
            user.token_version += 1

    record_audit_log(
        db,
        actor_user_id=admin.id,
        actor_role=admin.role,
        action="admin_user_updated",
        resource_type="user",
        resource_id=user.id,
        details={"role": user.role, "is_active": user.is_active},
    )
    db.commit()
    db.refresh(user)
    return _to_user_profile(user)


@router.get("/properties", response_model=list[PropertyPublicOut])
def admin_list_properties(
    admin: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
) -> list[PropertyPublicOut]:
    props = db.scalars(
        select(Property).options(joinedload(Property.images)).order_by(Property.created_at.desc())
    ).unique().all()
    return [serialize_property_for_user(db, p, admin) for p in props]


@router.patch("/properties/{property_id}/status", response_model=PropertyPublicOut)
def admin_update_property_status(
    property_id: int,
    listing_status: str,
    admin: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
) -> PropertyPublicOut:
    if listing_status not in {"active", "under_review", "inactive", "archived"}:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid listing_status.")
    prop = (
        db.execute(
            select(Property).options(joinedload(Property.images)).where(Property.id == property_id)
        )
        .unique()
        .scalar_one_or_none()
    )
    if prop is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Property not found.")
    prop.listing_status = listing_status
    record_audit_log(
        db,
        actor_user_id=admin.id,
        actor_role=admin.role,
        action="admin_property_status_updated",
        resource_type="property",
        resource_id=prop.id,
        details={"listing_status": listing_status},
    )
    db.commit()
    db.refresh(prop)
    return serialize_property_for_user(db, prop, admin)


@router.get("/matches", response_model=list[PropertyMatchOut])
def admin_list_matches(
    admin: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
) -> list[PropertyMatchOut]:
    matches = db.scalars(
        select(PropertyMatch)
        .options(
            joinedload(PropertyMatch.property).joinedload(Property.images),
            joinedload(PropertyMatch.revision),
            joinedload(PropertyMatch.disclosure),
            joinedload(PropertyMatch.responses),
            joinedload(PropertyMatch.requirement).joinedload(Requirement.customer),
            joinedload(PropertyMatch.requirement).joinedload(Requirement.criteria),
        )
        .order_by(PropertyMatch.created_at.desc())
    ).unique().all()
    return [serialize_match(db, m, admin) for m in matches]


@router.get("/audit-logs", response_model=list[AuditLogOut])
def admin_audit_logs(
    _admin: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
) -> list[AuditLogOut]:
    logs = db.scalars(select(AuditLog).order_by(AuditLog.created_at.desc()).limit(150)).all()
    out: list[AuditLogOut] = []
    for log in logs:
        try:
            details = json.loads(log.details_json)
        except json.JSONDecodeError:
            details = {}
        out.append(
            AuditLogOut(
                id=log.id,
                actor_user_id=log.actor_user_id,
                actor_role=log.actor_role,
                action=log.action,
                resource_type=log.resource_type,
                resource_id=log.resource_id,
                details=details if isinstance(details, dict) else {},
                status=log.status,
                created_at=log.created_at,
            )
        )
    return out


@router.get("/ai-logs", response_model=list[AIActivityLogOut])
def admin_ai_logs(
    _admin: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
) -> list[AIActivityLogOut]:
    rows = db.scalars(select(AIActivityLog).order_by(AIActivityLog.created_at.desc()).limit(100)).all()
    return [
        AIActivityLogOut(
            id=r.id,
            user_id=r.user_id,
            agent_name=r.agent_name,
            task_type=r.task_type,
            provider=r.provider,
            model_name=r.model_name,
            status=r.status,
            input_summary=r.input_summary,
            output_summary=r.output_summary,
            error_message=r.error_message,
            latency_ms=r.latency_ms,
            created_at=r.created_at,
        )
        for r in rows
    ]

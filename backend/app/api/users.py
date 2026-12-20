"""User profile management routes."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.auth import _to_user_profile
from app.db.database import get_db
from app.db.models import User
from app.schemas.auth import UserProfileResponse, UserProfileUpdate
from app.services.audit import record_audit_log
from app.services.auth_deps import get_current_user

router = APIRouter(prefix="/users", tags=["users"])


@router.get("/me", response_model=UserProfileResponse)
def read_profile(current_user: User = Depends(get_current_user)) -> UserProfileResponse:
    return _to_user_profile(current_user)


@router.put("/me", response_model=UserProfileResponse)
def update_profile(
    payload: UserProfileUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> UserProfileResponse:
    """Update the authenticated user's own profile fields."""
    if payload.full_name is not None:
        current_user.full_name = payload.full_name.strip()
    if payload.phone is not None:
        current_user.phone = payload.phone.strip() or None
    if payload.city is not None:
        current_user.city = payload.city.strip()

    record_audit_log(
        db,
        actor_user_id=current_user.id,
        actor_role=current_user.role,
        action="profile_updated",
        resource_type="user",
        resource_id=current_user.id,
    )
    db.commit()
    db.refresh(current_user)
    return _to_user_profile(current_user)

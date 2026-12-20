"""Authentication routes: registration, login, token invalidation logout, and current user."""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import create_access_token, hash_password, verify_password
from app.db.database import get_db
from app.db.models import User
from app.schemas.auth import (
    AuthTokenResponse,
    LoginRequest,
    RegisterRequest,
    UserProfileResponse,
)
from app.services.audit import record_audit_log
from app.services.auth_deps import get_current_user

router = APIRouter(prefix="/auth", tags=["auth"])


def _to_user_profile(user: User) -> UserProfileResponse:
    return UserProfileResponse(
        id=user.id,
        full_name=user.full_name,
        email=user.email,
        phone=user.phone,
        role=user.role,  # type: ignore[arg-type]
        city=user.city,
        is_active=user.is_active,
        created_at=user.created_at,
    )


@router.post("/register", response_model=AuthTokenResponse, status_code=status.HTTP_201_CREATED)
def register(payload: RegisterRequest, db: Session = Depends(get_db)) -> AuthTokenResponse:
    """Register a new buyer, seller, tenant, landlord, or broker account."""
    existing = db.scalar(select(User).where(User.email == payload.email))
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists.",
        )

    user = User(
        full_name=payload.full_name.strip(),
        email=payload.email,
        phone=payload.phone.strip() if payload.phone else None,
        password_hash=hash_password(payload.password),
        role=payload.role,
        city=payload.city.strip(),
        is_active=True,
        token_version=1,
    )
    db.add(user)
    db.flush()

    record_audit_log(
        db,
        actor_user_id=user.id,
        actor_role=user.role,
        action="user_registered",
        resource_type="user",
        resource_id=user.id,
        details={"email": user.email, "role": user.role},
    )
    db.commit()
    db.refresh(user)

    token = create_access_token(
        user_id=user.id,
        email=user.email,
        role=user.role,
        token_version=user.token_version,
    )
    return AuthTokenResponse(access_token=token, user=_to_user_profile(user))


@router.post("/login", response_model=AuthTokenResponse)
def login(payload: LoginRequest, db: Session = Depends(get_db)) -> AuthTokenResponse:
    """Verify credentials and issue a signed JWT access token."""
    user = db.scalar(select(User).where(User.email == payload.email))
    if user is None or not verify_password(payload.password, user.password_hash):
        record_audit_log(
            db,
            action="login_failed",
            resource_type="user",
            details={"email": payload.email},
            status="denied",
        )
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )

    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="This account has been deactivated by an administrator.",
        )

    record_audit_log(
        db,
        actor_user_id=user.id,
        actor_role=user.role,
        action="user_logged_in",
        resource_type="user",
        resource_id=user.id,
    )
    db.commit()

    token = create_access_token(
        user_id=user.id,
        email=user.email,
        role=user.role,
        token_version=user.token_version,
    )
    return AuthTokenResponse(access_token=token, user=_to_user_profile(user))


@router.post("/logout")
def logout(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, str]:
    """Invalidate all previously issued JWTs for the current user by bumping token_version."""
    current_user.token_version += 1
    record_audit_log(
        db,
        actor_user_id=current_user.id,
        actor_role=current_user.role,
        action="user_logged_out",
        resource_type="user",
        resource_id=current_user.id,
    )
    db.commit()
    return {"message": "Logged out successfully. Previous session tokens have been invalidated."}


@router.get("/me", response_model=UserProfileResponse)
def get_me(current_user: User = Depends(get_current_user)) -> UserProfileResponse:
    """Return the authenticated user's profile."""
    return _to_user_profile(current_user)

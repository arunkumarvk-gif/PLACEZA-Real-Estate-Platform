"""Property listing CRUD routes with backend-enforced RBAC and disclosure filtering."""

import json

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.db.database import get_db
from app.db.models import Property, PropertyImage, User
from app.schemas.property import (
    PropertyCreateRequest,
    PropertyPublicOut,
    PropertyUpdateRequest,
)
from app.services.audit import record_audit_log
from app.services.auth_deps import (
    can_manage_property,
    get_current_user,
    get_optional_user,
    require_roles,
)
from app.services.disclosure import serialize_property_for_user

router = APIRouter(prefix="/properties", tags=["properties"])

LISTING_ROLES = ("seller", "landlord", "broker", "admin")


@router.get("", response_model=list[PropertyPublicOut])
def list_properties(
    db: Session = Depends(get_db),
    current_user: User | None = Depends(get_optional_user),
) -> list[PropertyPublicOut]:
    """List active properties with restricted fields masked unless approved."""
    props = db.scalars(
        select(Property)
        .options(joinedload(Property.images))
        .where(Property.listing_status == "active")
        .order_by(Property.created_at.desc())
    ).unique().all()
    return [serialize_property_for_user(db, prop, current_user) for prop in props]


@router.get("/mine", response_model=list[PropertyPublicOut])
def list_my_properties(
    current_user: User = Depends(require_roles(*LISTING_ROLES)),
    db: Session = Depends(get_db),
) -> list[PropertyPublicOut]:
    """List properties owned or broker-managed by the authenticated user."""
    stmt = select(Property).options(joinedload(Property.images)).order_by(Property.created_at.desc())
    if current_user.role != "admin":
        stmt = stmt.where(
            (Property.owner_id == current_user.id)
            | (Property.managed_by_broker_id == current_user.id)
        )
    props = db.scalars(stmt).unique().all()
    return [serialize_property_for_user(db, prop, current_user) for prop in props]


@router.post("", response_model=PropertyPublicOut, status_code=status.HTTP_201_CREATED)
def create_property(
    payload: PropertyCreateRequest,
    current_user: User = Depends(require_roles(*LISTING_ROLES)),
    db: Session = Depends(get_db),
) -> PropertyPublicOut:
    """Create a new Bengaluru property listing (restricted to sellers, landlords, brokers, admins)."""
    broker_id = payload.managed_by_broker_id
    if broker_id is not None:
        broker_user = db.get(User, broker_id)
        if broker_user is None or not broker_user.is_active or broker_user.role != "broker":
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="managed_by_broker_id must reference an active broker account.",
            )
    elif current_user.role == "broker":
        broker_id = current_user.id

    prop = Property(
        owner_id=current_user.id,
        managed_by_broker_id=broker_id,
        title=payload.title.strip(),
        description=payload.description.strip(),
        property_category=payload.property_category,
        property_type=payload.property_type.strip(),
        transaction_type=payload.transaction_type,
        locality=payload.locality.strip(),
        city=payload.city.strip(),
        landmark=payload.landmark.strip() if payload.landmark else None,
        full_address=payload.full_address.strip(),
        owner_contact_note=payload.owner_contact_note.strip() if payload.owner_contact_note else None,
        viewing_instructions=payload.viewing_instructions.strip() if payload.viewing_instructions else None,
        price=payload.price,
        security_deposit=payload.security_deposit,
        bedrooms=payload.bedrooms,
        bathrooms=payload.bathrooms,
        area_sqft=payload.area_sqft,
        furnishing=payload.furnishing,
        amenities_json=json.dumps([a.strip() for a in payload.amenities if a.strip()]),
        listing_status="active",
        verification_status="pending_review",
        is_sample_data=False,
    )
    db.add(prop)
    db.flush()

    if payload.image_urls:
        for idx, url in enumerate(payload.image_urls[:8]):
            clean_url = url.strip()
            if clean_url:
                db.add(
                    PropertyImage(
                        property_id=prop.id,
                        image_url=clean_url,
                        caption=f"{prop.locality} property view {idx + 1}",
                        is_primary=(idx == 0),
                        is_restricted=False,
                    )
                )
    else:
        db.add(
            PropertyImage(
                property_id=prop.id,
                image_url=f"https://placehold.co/800x500/0f172a/38bdf8?text={prop.locality.replace(' ', '+')}",
                caption=f"Preview for {prop.locality}",
                is_primary=True,
                is_restricted=False,
            )
        )

    record_audit_log(
        db,
        actor_user_id=current_user.id,
        actor_role=current_user.role,
        action="property_created",
        resource_type="property",
        resource_id=prop.id,
        details={"title": prop.title, "locality": prop.locality, "price": prop.price},
    )
    db.commit()
    db.refresh(prop)
    return serialize_property_for_user(db, prop, current_user)


@router.get("/{property_id}", response_model=PropertyPublicOut)
def get_property(
    property_id: int,
    db: Session = Depends(get_db),
    current_user: User | None = Depends(get_optional_user),
) -> PropertyPublicOut:
    """Return a single property with strict backend disclosure filtering."""
    prop = (
        db.execute(
            select(Property).options(joinedload(Property.images)).where(Property.id == property_id)
        )
        .unique()
        .scalar_one_or_none()
    )
    if prop is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Property not found.")
    if prop.listing_status != "active" and (
        current_user is None or not can_manage_property(current_user, prop)
    ):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Property not found.")
    return serialize_property_for_user(db, prop, current_user)


@router.put("/{property_id}", response_model=PropertyPublicOut)
def update_property(
    property_id: int,
    payload: PropertyUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> PropertyPublicOut:
    """Update an existing property if the user is its owner, authorized broker, or admin."""
    prop = (
        db.execute(
            select(Property).options(joinedload(Property.images)).where(Property.id == property_id)
        )
        .unique()
        .scalar_one_or_none()
    )
    if prop is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Property not found.")
    if not can_manage_property(current_user, prop):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You are not authorized to modify this listing.",
        )

    updates = payload.model_dump(exclude_unset=True)
    if "amenities" in updates:
        prop.amenities_json = json.dumps(
            [a.strip() for a in (updates.pop("amenities") or []) if a.strip()]
        )
    for field, value in updates.items():
        setattr(prop, field, value)

    record_audit_log(
        db,
        actor_user_id=current_user.id,
        actor_role=current_user.role,
        action="property_updated",
        resource_type="property",
        resource_id=prop.id,
        details={"updated_fields": list(updates.keys())},
    )
    db.commit()
    db.refresh(prop)
    return serialize_property_for_user(db, prop, current_user)


@router.delete("/{property_id}")
def delete_property(
    property_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, str]:
    """Archive/deactivate a property listing (safe soft-delete preserving audit history)."""
    prop = db.get(Property, property_id)
    if prop is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Property not found.")
    if not can_manage_property(current_user, prop):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You are not authorized to archive this listing.",
        )

    prop.listing_status = "archived"
    record_audit_log(
        db,
        actor_user_id=current_user.id,
        actor_role=current_user.role,
        action="property_archived",
        resource_type="property",
        resource_id=prop.id,
    )
    db.commit()
    return {"message": f"Property #{property_id} archived."}

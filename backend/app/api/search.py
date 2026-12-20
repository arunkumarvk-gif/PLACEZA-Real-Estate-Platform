"""Structured property search routes for Bengaluru."""

from fastapi import APIRouter, Depends, Query
from sqlalchemy import or_, select
from sqlalchemy.orm import Session, joinedload

from app.db.database import get_db
from app.db.models import Property, User
from app.schemas.property import PropertyPublicOut
from app.services.auth_deps import get_optional_user
from app.services.disclosure import serialize_property_for_user

router = APIRouter(prefix="/search", tags=["search"])


@router.get("", response_model=list[PropertyPublicOut])
def search_properties(
    q: str | None = Query(default=None, max_length=150),
    property_category: str | None = Query(default=None),
    property_type: str | None = Query(default=None),
    transaction_type: str | None = Query(default=None),
    locality: str | None = Query(default=None),
    min_price: int | None = Query(default=None, ge=0),
    max_price: int | None = Query(default=None, ge=0),
    bedrooms: int | None = Query(default=None, ge=0),
    furnishing: str | None = Query(default=None),
    db: Session = Depends(get_db),
    current_user: User | None = Depends(get_optional_user),
) -> list[PropertyPublicOut]:
    """Filter active Bengaluru properties while masking restricted disclosure fields."""
    stmt = (
        select(Property)
        .options(joinedload(Property.images))
        .where(Property.listing_status == "active")
    )

    if q:
        pattern = f"%{q.strip()}%"
        stmt = stmt.where(
            or_(
                Property.title.ilike(pattern),
                Property.description.ilike(pattern),
                Property.locality.ilike(pattern),
                Property.landmark.ilike(pattern),
            )
        )
    if property_category:
        stmt = stmt.where(Property.property_category == property_category)
    if property_type:
        stmt = stmt.where(Property.property_type == property_type)
    if transaction_type:
        stmt = stmt.where(Property.transaction_type == transaction_type)
    if locality:
        stmt = stmt.where(Property.locality.ilike(f"%{locality.strip()}%"))
    if min_price is not None:
        stmt = stmt.where(Property.price >= min_price)
    if max_price is not None:
        stmt = stmt.where(Property.price <= max_price)
    if bedrooms is not None:
        stmt = stmt.where(Property.bedrooms == bedrooms)
    if furnishing:
        stmt = stmt.where(Property.furnishing == furnishing)

    props = db.scalars(stmt.order_by(Property.price.asc())).unique().all()
    return [serialize_property_for_user(db, prop, current_user) for prop in props]

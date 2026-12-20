"""Property comparison route supporting 2 to 4 properties with disclosure protection."""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.db.database import get_db
from app.db.models import Property, User
from app.schemas.property import CompareRequest, CompareResponse
from app.services.auth_deps import get_optional_user
from app.services.disclosure import serialize_property_for_user

router = APIRouter(prefix="/compare", tags=["compare"])


@router.post("", response_model=CompareResponse)
def compare_properties(
    payload: CompareRequest,
    db: Session = Depends(get_db),
    current_user: User | None = Depends(get_optional_user),
) -> CompareResponse:
    """Compare 2 to 4 properties side by side without leaking restricted fields."""
    unique_ids = list(dict.fromkeys(payload.property_ids))
    if len(unique_ids) < 2:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Please select at least 2 distinct properties to compare.",
        )

    props = db.scalars(
        select(Property)
        .options(joinedload(Property.images))
        .where(Property.id.in_(unique_ids))
    ).unique().all()

    if len(props) < 2:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="One or more selected properties were not found.",
        )

    serialized = [serialize_property_for_user(db, prop, current_user) for prop in props]
    prices = [p.price for p in props]
    areas = [p.area_sqft for p in props]
    ppsf = {p.id: round(p.price / max(1, p.area_sqft), 2) for p in props}

    return CompareResponse(
        properties=serialized,
        price_range={"min": min(prices), "max": max(prices)},
        area_range={"min": min(areas), "max": max(areas)},
        price_per_sqft=ppsf,
    )

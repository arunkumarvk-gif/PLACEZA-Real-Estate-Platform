"""Property matching routes for customers and authorized sellers/landlords/brokers."""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.api.requirements import serialize_match_list_response, serialize_match_response
from app.db.database import get_db
from app.db.models import Property, PropertyMatch, Requirement, RequirementRevision, User
from app.schemas.matching import PropertyMatchOut
from app.services.auth_deps import can_manage_property, get_current_user, require_roles
from app.services.matching_engine import SUPERSEDED_MATCH_STATUS

router = APIRouter(prefix="/matches", tags=["matches"])


@router.get("", response_model=list[PropertyMatchOut])
def list_my_matches(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[PropertyMatchOut]:
    """List matches relevant to the authenticated user (exact matches always first)."""
    stmt = (
        select(PropertyMatch)
        .join(Requirement, Requirement.id == PropertyMatch.requirement_id)
        .join(RequirementRevision, RequirementRevision.id == PropertyMatch.revision_id)
        .join(Property, Property.id == PropertyMatch.property_id)
        .where(PropertyMatch.status != SUPERSEDED_MATCH_STATUS)
        .where(
            RequirementRevision.requirement_id == Requirement.id,
            RequirementRevision.revision_number == Requirement.current_revision_number,
        )
        .options(
            joinedload(PropertyMatch.property).joinedload(Property.images),
            joinedload(PropertyMatch.revision),
            joinedload(PropertyMatch.disclosure),
            joinedload(PropertyMatch.responses),
            joinedload(PropertyMatch.requirement).joinedload(Requirement.customer),
            joinedload(PropertyMatch.requirement).joinedload(Requirement.criteria),
        )
    )
    if current_user.role in {"buyer", "tenant"}:
        stmt = stmt.where(Requirement.customer_id == current_user.id)
    elif current_user.role in {"seller", "landlord", "broker"}:
        stmt = stmt.where(
            (Property.owner_id == current_user.id)
            | (Property.managed_by_broker_id == current_user.id)
        )

    matches = db.scalars(stmt).unique().all()
    matches.sort(key=lambda m: (0 if m.match_type == "exact" else 1, -m.score, m.id))

    # A property can legitimately participate in multiple submitted requirements.
    # Return it once in the user's aggregated results, preferring an exact match,
    # then the highest-scoring match for that property.
    unique_by_property: dict[int, PropertyMatch] = {}
    for match in matches:
        current = unique_by_property.get(match.property_id)
        if current is None:
            unique_by_property[match.property_id] = match
            continue
        match_rank = (0 if match.match_type == "exact" else 1, -match.score)
        current_rank = (0 if current.match_type == "exact" else 1, -current.score)
        if match_rank < current_rank:
            unique_by_property[match.property_id] = match

    matches = list(unique_by_property.values())
    matches.sort(key=lambda m: (0 if m.match_type == "exact" else 1, -m.score, m.property_id))
    return serialize_match_list_response(db, matches, current_user)


@router.get("/seller-inbox", response_model=list[PropertyMatchOut])
def seller_inbox(
    current_user: User = Depends(require_roles("seller", "landlord", "broker", "admin")),
    db: Session = Depends(get_db),
) -> list[PropertyMatchOut]:
    """Return matching opportunities sent to the authorized seller, landlord, or broker."""
    stmt = (
        select(PropertyMatch)
        .join(Requirement, Requirement.id == PropertyMatch.requirement_id)
        .join(RequirementRevision, RequirementRevision.id == PropertyMatch.revision_id)
        .join(Property, Property.id == PropertyMatch.property_id)
        .where(PropertyMatch.status != SUPERSEDED_MATCH_STATUS)
        .where(
            RequirementRevision.requirement_id == Requirement.id,
            RequirementRevision.revision_number == Requirement.current_revision_number,
        )
        .options(
            joinedload(PropertyMatch.property).joinedload(Property.images),
            joinedload(PropertyMatch.revision),
            joinedload(PropertyMatch.disclosure),
            joinedload(PropertyMatch.responses),
            joinedload(PropertyMatch.requirement).joinedload(Requirement.customer),
            joinedload(PropertyMatch.requirement).joinedload(Requirement.criteria),
        )
    )
    if current_user.role != "admin":
        stmt = stmt.where(
            (Property.owner_id == current_user.id)
            | (Property.managed_by_broker_id == current_user.id)
        )
    matches = db.scalars(stmt).unique().all()
    matches.sort(key=lambda m: (0 if m.status == "pending_seller" else 1, -m.score, -m.id))
    return serialize_match_list_response(
        db, matches, current_user, seller_view=True
    )


@router.get("/{match_id}", response_model=PropertyMatchOut)
def get_match_detail(
    match_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> PropertyMatchOut:
    """Fetch a single match if the user is the customer, authorized seller/broker, or admin."""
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

    is_customer = match.requirement.customer_id == current_user.id
    is_manager = can_manage_property(current_user, match.property)
    if not (is_customer or is_manager):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied.")

    return serialize_match_response(db, match, current_user)

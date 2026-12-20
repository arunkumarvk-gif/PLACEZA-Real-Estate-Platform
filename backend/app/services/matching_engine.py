"""Deterministic property matching engine with strict mandatory criteria enforcement."""

import json
from dataclasses import dataclass
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.agents.requirement_matching_agent import COMMERCIAL_OFFICE_OR_INDUSTRIAL
from app.db.models import (
    DisclosureRecord,
    Property,
    PropertyMatch,
    Requirement,
    RequirementCriteria,
    RequirementRevision,
    User,
)
from app.services.notifications import create_notification
from app.services.localities import (
    canonicalize_localities,
    normalize_locality,
)

SUPPORTED_MANDATORY_FIELDS = frozenset(
    {
        "property_category",
        "property_type",
        "transaction_type",
        "locality",
        "min_budget",
        "max_budget",
        "bedrooms",
        "min_area_sqft",
        "furnishing",
    }
)
SUPPORTED_PROPERTY_TYPES = frozenset(
    {
        "residential_apartment",
        "independent_house",
        "villa",
        "commercial_office",
        "commercial_retail",
        "commercial_industrial",
        "commercial_building",
        COMMERCIAL_OFFICE_OR_INDUSTRIAL,
    }
)
BHK_MAX = 20
AREA_SQFT_MAX = 1_000_000
BUDGET_MAX_INR = 10_000_000_000
SUPERSEDED_MATCH_STATUS = "superseded"
UNSUPPORTED_MANDATORY_SENTINEL = "unsupported_mandatory_criteria"

# Bengaluru micro-market adjacency map used ONLY for close matches (never overrides mandatory locality)
BENGALURU_ADJACENT_LOCALITIES: dict[str, set[str]] = {
    "whitefield": {"brookefield", "marathahalli", "hoodi", "varthur", "kr puram"},
    "brookefield": {"whitefield", "marathahalli", "kundalahalli"},
    "marathahalli": {"whitefield", "brookefield", "bellandur", "hal"},
    "indiranagar": {"domlur", "ulsoor", "koramangala", "cv raman nagar"},
    "koramangala": {"hsr layout", "indiranagar", "btm layout", "ejipura"},
    "hsr layout": {"koramangala", "bellandur", "btm layout", "sarjapur road"},
    "bellandur": {"hsr layout", "marathahalli", "sarjapur road"},
    "hebbal": {"yelahanka", "sahakara nagar", "nagawara"},
    "yelahanka": {"hebbal", "jakkur"},
    "mg road": {"ulsoor", "indiranagar", "richmond town", "church street"},
    "electronic city": {"bommanahalli", "hsr layout", "attibele"},
    "jayanagar": {"jp nagar", "btm layout", "basavanagudi"},
}


def _normalize_city(value: str | None) -> str:
    normalized = (value or "").strip().casefold()
    if normalized in {"bangalore", "bengaluru", "bengaluru urban", "bangalore urban"}:
        return "bengaluru"
    return normalized


def _locality_distance_hops(loc_a: str, loc_b: str) -> int | None:
    """Return graph hops between known Bengaluru localities; None means unknown."""
    start, target = normalize_locality(loc_a), normalize_locality(loc_b)
    if not start or not target:
        return None
    if start == target:
        return 0
    graph: dict[str, set[str]] = {
        normalize_locality(key): {normalize_locality(value) for value in values}
        for key, values in BENGALURU_ADJACENT_LOCALITIES.items()
    }
    for source, neighbors in list(graph.items()):
        for neighbor in neighbors:
            graph.setdefault(neighbor, set()).add(source)
    frontier, visited = [(start, 0)], {start}
    while frontier:
        current, hops = frontier.pop(0)
        for neighbor in graph.get(current, set()):
            if neighbor == target:
                return hops + 1
            if neighbor not in visited:
                visited.add(neighbor)
                frontier.append((neighbor, hops + 1))
    return None


@dataclass
class MatchCandidate:
    property_obj: Property
    match_type: str  # "exact" | "close"
    score: float
    matched_criteria: list[str]
    mismatched_criteria: list[str]
    explanation: str


def _parse_json_list(raw: str | None) -> list[str]:
    if not raw:
        return []
    try:
        data = json.loads(raw)
        return [str(x) for x in data] if isinstance(data, list) else []
    except json.JSONDecodeError:
        return []


def _mandatory_fields(raw: str | None) -> set[str] | None:
    if not isinstance(raw, str):
        return None
    try:
        parsed = json.loads(raw)
    except json.JSONDecodeError:
        return None
    if not isinstance(parsed, list) or any(
        not isinstance(field, str) or not field.strip()
        for field in parsed
    ):
        return None
    fields = {"property_category", "transaction_type"}
    fields.update(field.strip().casefold() for field in parsed)
    return fields


def _is_positive_integer(value) -> bool:
    return isinstance(value, int) and not isinstance(value, bool) and value > 0


def _preferred_localities(
    criteria: RequirementCriteria,
) -> tuple[list[str], bool]:
    raw = getattr(criteria, "preferred_localities_json", None)
    if raw is None:
        values = [getattr(criteria, "locality", None)]
    else:
        try:
            values = json.loads(raw)
        except (json.JSONDecodeError, TypeError):
            return [], True
        if not isinstance(values, list):
            return [], True
        if not values and getattr(criteria, "locality", None):
            values = [criteria.locality]

    canonical, invalid = canonicalize_localities(values)
    return [normalize_locality(value) for value in canonical], bool(invalid)


def _mandatory_value_is_usable(field: str, criteria: RequirementCriteria) -> bool:
    value = getattr(criteria, field, None)
    if field == "property_category":
        return isinstance(value, str) and value.casefold() in {"residential", "commercial"}
    if field == "property_type":
        return isinstance(value, str) and value.casefold() in SUPPORTED_PROPERTY_TYPES
    if field == "transaction_type":
        return isinstance(value, str) and value.casefold() in {"sale", "rent"}
    if field == "locality":
        localities, invalid = _preferred_localities(criteria)
        return bool(localities) and not invalid
    if field in {"min_budget", "max_budget"}:
        return _is_positive_integer(value) and value <= BUDGET_MAX_INR
    if field == "bedrooms":
        return _is_positive_integer(value) and value <= BHK_MAX
    if field == "min_area_sqft":
        return _is_positive_integer(value) and value <= AREA_SQFT_MAX
    if field == "furnishing":
        return isinstance(value, str) and value.casefold() in {
            "unfurnished",
            "semi_furnished",
            "furnished",
        }
    return False


def _invalid_mandatory_fields(criteria: RequirementCriteria) -> set[str]:
    mandatory_fields = _mandatory_fields(criteria.mandatory_fields_json)
    if mandatory_fields is None:
        return {UNSUPPORTED_MANDATORY_SENTINEL}

    invalid_fields = (
        {UNSUPPORTED_MANDATORY_SENTINEL}
        if mandatory_fields - SUPPORTED_MANDATORY_FIELDS
        else set()
    )
    invalid_fields.update(
        field
        for field in mandatory_fields & SUPPORTED_MANDATORY_FIELDS
        if not _mandatory_value_is_usable(field, criteria)
    )

    min_budget = getattr(criteria, "min_budget", None)
    max_budget = getattr(criteria, "max_budget", None)
    if (
        mandatory_fields & {"min_budget", "max_budget"}
        and _is_positive_integer(min_budget)
        and _is_positive_integer(max_budget)
        and min_budget > max_budget
    ):
        invalid_fields.update(mandatory_fields & {"min_budget", "max_budget"})
    return invalid_fields


def _supersede_match(match: PropertyMatch, at: datetime) -> None:
    match.status = SUPERSEDED_MATCH_STATUS
    if match.disclosure is not None:
        match.disclosure.is_disclosed = False
        match.disclosure.revoked_at = at


def supersede_requirement_matches(
    db: Session,
    requirement: Requirement,
) -> None:
    """Keep prior match history while withdrawing it from current matching results."""
    matches = db.scalars(
        select(PropertyMatch)
        .options(joinedload(PropertyMatch.disclosure))
        .where(PropertyMatch.requirement_id == requirement.id)
    ).unique().all()
    now = datetime.now(timezone.utc)
    for match in matches:
        _supersede_match(match, now)


def _mark_requirement_needs_clarification(
    requirement: Requirement,
    invalid_fields: set[str],
) -> None:
    requirement.status = "needs_clarification"
    if requirement.criteria is not None:
        missing_fields = set(_parse_json_list(requirement.criteria.missing_fields_json))
        missing_fields.update(invalid_fields)
        requirement.criteria.missing_fields_json = json.dumps(sorted(missing_fields))
    questions = _parse_json_list(requirement.clarification_questions_json)
    questions.append(
        "Mandatory criteria are missing, invalid, or unsupported. Please clarify them before matching."
    )
    requirement.clarification_questions_json = json.dumps(list(dict.fromkeys(questions)))


def _are_localities_adjacent(loc_a: str, loc_b: str) -> bool:
    return _locality_distance_hops(loc_a, loc_b) in {0, 1}


def evaluate_property_against_criteria(
    prop: Property,
    criteria: RequirementCriteria,
) -> MatchCandidate | None:
    """Evaluate a single active property strictly against mandatory & flexible criteria."""
    if _invalid_mandatory_fields(criteria):
        return None
    preferred_localities, invalid_localities = _preferred_localities(criteria)
    if invalid_localities:
        return None
    mandatory = _mandatory_fields(criteria.mandatory_fields_json) or set()
    # City, transaction type, category, and property type are eligibility rules.
    requested_city = _normalize_city(criteria.city)
    property_city = _normalize_city(prop.city)
    if requested_city and property_city != requested_city:
        return None
    if criteria.transaction_type and prop.transaction_type.lower() != criteria.transaction_type.lower():
        return None
    if criteria.property_category and prop.property_category.lower() != criteria.property_category.lower():
        return None

    matched: list[str] = []
    mismatched: list[str] = []
    score = 100.0
    is_exact = True

    if criteria.transaction_type:
        matched.append(f"Transaction: {prop.transaction_type}")
    if criteria.property_category:
        matched.append(f"Category: {prop.property_category}")

    # Property type check
    if criteria.property_type:
        requested_type = criteria.property_type.casefold()
        property_type = prop.property_type.casefold()
        if requested_type == COMMERCIAL_OFFICE_OR_INDUSTRIAL:
            allowed_types = {"commercial_office", "commercial_industrial"}
            if property_type not in allowed_types:
                return None
            matched.append(f"Type: {property_type}")
        elif property_type == requested_type:
            matched.append(f"Type: {prop.property_type}")
        else:
            # A requested property type is an eligibility constraint. For example,
            # villa searches must never fall back to apartments or houses.
            return None

    # Locality is strict only when explicitly marked mandatory. Otherwise rank nearby
    # localities first using the curated adjacency graph; unknown distances are disclosed.
    if preferred_localities:
        prop_loc = normalize_locality(prop.locality)
        if prop_loc in preferred_localities:
            matched.append(f"Locality: {prop.locality}")
        elif "locality" in mandatory:
            return None
        else:
            known_hops = [
                hops
                for locality in preferred_localities
                if (hops := _locality_distance_hops(locality, prop_loc)) is not None
            ]
            hops = min(known_hops) if known_hops else None
            is_exact = False
            if hops == 1:
                score -= 12
                mismatched.append(
                    f"Nearby locality: {prop.locality} (one locality hop from "
                    f"{', '.join(preferred_localities)})"
                )
            elif hops is not None:
                score -= min(28, 12 + (hops - 1) * 8)
                mismatched.append(
                    f"Nearby locality: {prop.locality} ({hops} locality hops from "
                    f"{', '.join(preferred_localities)})"
                )
            else:
                score -= 25
                mismatched.append(
                    f"Locality: {prop.locality} (preferred "
                    f"{', '.join(preferred_localities)}; precise distance unavailable)"
                )

    # Bedrooms check
    if criteria.bedrooms is not None:
        if prop.bedrooms == criteria.bedrooms:
            matched.append(f"Bedrooms: {prop.bedrooms} BHK")
        elif "bedrooms" in mandatory:
            return None
        elif prop.bedrooms is not None:
            is_exact = False
            score -= min(20.0, 8.0 + 4.0 * abs(prop.bedrooms - criteria.bedrooms))
            mismatched.append(f"Bedrooms: {prop.bedrooms} BHK (requested {criteria.bedrooms} BHK)")
        else:
            return None

    # Budget is a hard boundary only when the user explicitly marks that bound mandatory.
    # Otherwise, retain over/under-budget options as lower-ranked alternatives.
    if criteria.max_budget is not None or criteria.min_budget is not None:
        low = criteria.min_budget or 0
        high = criteria.max_budget
        within_lower = low == 0 or prop.price >= low
        within_upper = high is None or prop.price <= high
        if within_lower and within_upper:
            matched.append(f"Within budget (₹{prop.price:,})")
        else:
            if "max_budget" in mandatory and high is not None and prop.price > high:
                return None
            if "min_budget" in mandatory and low > 0 and prop.price < low:
                return None
            is_exact = False
            if high is not None and prop.price > high and high > 0:
                diff_pct = (prop.price - high) / high * 100
                score -= min(60.0, max(12.0, diff_pct * 0.6))
                mismatched.append(f"Over budget: ₹{prop.price:,} ({diff_pct:,.0f}% above maximum ₹{high:,})")
            elif low > 0 and prop.price < low:
                diff_pct = (low - prop.price) / low * 100
                score -= min(45.0, max(8.0, diff_pct * 0.4))
                mismatched.append(f"Below requested range: ₹{prop.price:,} (minimum ₹{low:,})")

    # Furnishing check (soft unless marked mandatory)
    if criteria.furnishing:
        if prop.furnishing.lower() == criteria.furnishing.lower():
            matched.append(f"Furnishing: {prop.furnishing}")
        elif "furnishing" in mandatory:
            return None
        else:
            is_exact = False
            score -= 6
            mismatched.append(f"Furnishing: {prop.furnishing} (preferred {criteria.furnishing})")

    # Minimum area check
    if criteria.min_area_sqft is not None:
        if prop.area_sqft >= criteria.min_area_sqft:
            matched.append(f"Area: {prop.area_sqft} sq.ft")
        elif "min_area_sqft" in mandatory:
            return None
        else:
            is_exact = False
            shortfall_pct = (criteria.min_area_sqft - prop.area_sqft) / criteria.min_area_sqft * 100
            score -= min(30.0, max(8.0, 8.0 + shortfall_pct * 0.25))
            mismatched.append(f"Area: {prop.area_sqft} sq.ft (requested >= {criteria.min_area_sqft})")

    # Soft amenity preferences affect ranking, never eligibility.
    requested_preferences = {item.casefold() for item in _parse_json_list(criteria.preferences_json)}
    available_amenities = {item.casefold() for item in _parse_json_list(prop.amenities_json)}
    for preference in sorted(requested_preferences):
        if any(preference in amenity for amenity in available_amenities):
            matched.append(f"Amenity: {preference}")
        else:
            is_exact = False
            score -= 3
            mismatched.append(f"Preferred amenity unavailable: {preference}")

    if score < 40:
        return None

    match_type = "exact" if is_exact else "close"
    if match_type == "exact":
        explanation = f"Exact match: satisfies all specified criteria ({', '.join(matched)})."
    else:
        explanation = (
            f"Close match: satisfies core category/transaction rules with minor differences "
            f"({'; '.join(mismatched)})."
        )

    return MatchCandidate(
        property_obj=prop,
        match_type=match_type,
        score=round(max(0.0, min(100.0, score)), 2),
        matched_criteria=matched,
        mismatched_criteria=mismatched,
        explanation=explanation,
    )


def run_matching_for_requirement(
    db: Session,
    requirement: Requirement,
) -> list[PropertyMatch]:
    """Search active listings, classify exact before close, and create pending seller matches."""
    revision = db.scalar(
        select(RequirementRevision).where(
            RequirementRevision.requirement_id == requirement.id,
            RequirementRevision.revision_number == requirement.current_revision_number,
        )
    )
    if revision is None:
        raise ValueError(
            "Requirement matching requires a persisted current revision."
        )

    if requirement.criteria is None:
        _mark_requirement_needs_clarification(
            requirement,
            {"property_category", "transaction_type"},
        )
        supersede_requirement_matches(db, requirement)
        db.flush()
        return []
    invalid_fields = _invalid_mandatory_fields(requirement.criteria)
    if invalid_fields:
        _mark_requirement_needs_clarification(requirement, invalid_fields)
        supersede_requirement_matches(db, requirement)
        db.flush()
        return []
    if requirement.status == "needs_clarification":
        supersede_requirement_matches(db, requirement)
        db.flush()
        return []

    properties = db.scalars(
        select(Property)
        .options(joinedload(Property.images))
        .where(Property.listing_status == "active")
    ).unique().all()

    candidates: list[MatchCandidate] = []
    for prop in properties:
        candidate = evaluate_property_against_criteria(prop, requirement.criteria)
        if candidate is not None:
            candidates.append(candidate)

    # Exact matches ALWAYS appear first, then sorted by descending score
    candidates.sort(
        key=lambda c: (0 if c.match_type == "exact" else 1, -c.score, c.property_obj.price)
    )

    existing_by_prop = {
        m.property_id: m
        for m in db.scalars(
            select(PropertyMatch).where(
                PropertyMatch.requirement_id == requirement.id,
                PropertyMatch.revision_id == revision.id,
            )
        ).all()
    }

    candidate_property_ids = {cand.property_obj.id for cand in candidates}
    now = datetime.now(timezone.utc)
    for property_id, existing in existing_by_prop.items():
        if property_id not in candidate_property_ids:
            _supersede_match(existing, now)

    persisted: list[PropertyMatch] = []
    for cand in candidates:
        existing = existing_by_prop.get(cand.property_obj.id)
        if existing is not None:
            if existing.status == SUPERSEDED_MATCH_STATUS:
                existing.status = "pending_seller"
                if existing.disclosure is not None:
                    existing.disclosure.is_disclosed = False
                    existing.disclosure.revoked_at = (
                        existing.disclosure.revoked_at or now
                    )
            existing.match_type = cand.match_type
            existing.score = cand.score
            existing.explanation = cand.explanation
            existing.matched_criteria_json = json.dumps(cand.matched_criteria)
            existing.mismatched_criteria_json = json.dumps(cand.mismatched_criteria)
            persisted.append(existing)
        else:
            match_row = PropertyMatch(
                requirement_id=requirement.id,
                revision_id=revision.id,
                property_id=cand.property_obj.id,
                match_type=cand.match_type,
                score=cand.score,
                explanation=cand.explanation,
                matched_criteria_json=json.dumps(cand.matched_criteria),
                mismatched_criteria_json=json.dumps(cand.mismatched_criteria),
                status="pending_seller",
            )
            db.add(match_row)
            db.flush()

            # Initialize locked DisclosureRecord (backend enforces is_disclosed=False until seller approval)
            db.add(
                DisclosureRecord(
                    match_id=match_row.id,
                    property_id=cand.property_obj.id,
                    customer_id=requirement.customer_id,
                    is_disclosed=False,
                    approved_fields_json="[]",
                )
            )
            recipient_ids = {
                recipient_id
                for recipient_id in (
                    cand.property_obj.owner_id,
                    cand.property_obj.managed_by_broker_id,
                )
                if recipient_id is not None
            }
            if recipient_ids:
                active_recipient_ids = db.scalars(
                    select(User.id).where(
                        User.id.in_(recipient_ids),
                        User.is_active.is_(True),
                    )
                ).all()
                for recipient_id in active_recipient_ids:
                    create_notification(
                        db,
                        recipient_id=recipient_id,
                        event_key=f"property-match:{match_row.id}:created",
                        notification_type="matching_opportunity",
                        title="New matching opportunity",
                        message="A property matches a buyer's current requirements. Review the opportunity to respond.",
                        related_entity_type="property_match",
                        related_entity_id=match_row.id,
                    )
            persisted.append(match_row)

    if persisted and requirement.status == "open":
        requirement.status = "matched"

    db.flush()
    return persisted

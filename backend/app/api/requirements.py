"""Natural-language property requirement submission and clarification routes."""

import json
import re

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.encoders import jsonable_encoder
from fastapi.responses import JSONResponse
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.agents.coordinator import coordinator
from app.agents.requirement_matching_agent import (
    COMMERCIAL_OFFICE_OR_INDUSTRIAL,
)
from app.db.database import get_db
from app.db.models import (
    PropertyMatch,
    Requirement,
    RequirementCriteria,
    RequirementRevision,
    User,
)
from app.schemas.matching import (
    CustomerClarificationRequest,
    DisclosureOut,
    PropertyMatchOut,
    RequirementCreateRequest,
    RequirementCriteriaOut,
    RequirementOut,
    SellerResponseOut,
)
from app.services.audit import record_audit_log
from app.services.auth_deps import get_current_user, require_roles
from app.services.disclosure import serialize_property_for_user
from app.services.matching_engine import (
    SUPERSEDED_MATCH_STATUS,
    SUPPORTED_MANDATORY_FIELDS as _SUPPORTED_MANDATORY_FIELDS,
    UNSUPPORTED_MANDATORY_SENTINEL as _UNSUPPORTED_MANDATORY_SENTINEL,
    supersede_requirement_matches,
)
from app.services.localities import (
    BENGALURU_LOCALITIES,
    canonicalize_localities,
    normalize_locality,
)

router = APIRouter(prefix="/requirements", tags=["requirements"])

CUSTOMER_ROLES = ("buyer", "tenant", "admin")
SELLER_ROLES = {"seller", "landlord", "broker"}

_PROPERTY_TYPE_LABELS = {
    "residential_apartment": "apartment",
    "independent_house": "independent house",
    "villa": "villa",
    "commercial_office": "office",
    "commercial_retail": "retail",
    "commercial_industrial": "industrial",
    COMMERCIAL_OFFICE_OR_INDUSTRIAL: "office or industrial workspace",
    "commercial_building": "commercial building",
}
_PREFERENCE_LABELS = {
    "parking": "parking",
    "metro": "metro access",
    "gym": "gym",
    "lift": "lift",
    "security": "security",
    "balcony": "balcony",
    "power backup": "power backup",
    "garden": "garden",
}
_NORMALIZED_LOCALITY_LABELS = {
    normalize_locality(locality): locality for locality in BENGALURU_LOCALITIES
}
_MISSING_MANDATORY_QUESTION = {
    "property_category": "Please specify a residential or commercial property.",
    "property_type": "Please specify a supported property type.",
    "transaction_type": "Please specify whether you want to buy or rent.",
    "locality": "Please specify a supported Bengaluru locality.",
    "min_budget": "Please specify a minimum budget.",
    "max_budget": "Please specify a maximum budget.",
    "bedrooms": "Please specify the required number of bedrooms.",
    "min_area_sqft": "Please specify the required minimum area.",
    "furnishing": "Please specify a supported furnishing preference.",
    "locality": "Please specify at least one supported Bengaluru locality.",
}
_SELLER_RESPONSE_EXCLUDE = {
    "customer_alias": True,
    "disclosure": {"customer_id": True},
}
_NUMERIC_CRITERIA = {
    "min_budget",
    "max_budget",
    "bedrooms",
    "min_area_sqft",
}
_PHONE_NUMBER_PATTERN = re.compile(
    r"(?<!\d)(?:\+?91[\s().-]*)?[6-9](?:[\s().-]*\d){9}(?!\d)"
)
_IDENTIFYING_NUMBER_PATTERN = re.compile(
    r"\b(?:personal\s+)?(?:id|identifier|aadhaar|aadhar|passport|account|customer)"
    r"\s*(?:number|no\.?|#)?\s*(?:is|[:=#-])?\s*"
    r"([0-9](?:[\s-]*[0-9]){3,17})\b",
    re.IGNORECASE,
)
_LONG_NUMBER_PATTERN = re.compile(r"(?<!\d)\d(?:[\d, -]*\d){7,}(?!\d)")
_CURRENCY_CONTEXT_PATTERN = re.compile(
    r"₹|\brs\.?\b|\binr\b|\bbudget\b|\b(?:cr|crores?|lakh|lakhs?|lac|lacs)\b",
    re.IGNORECASE,
)
_AREA_CONTEXT_PATTERN = re.compile(r"\b(?:sq\.?\s*ft|sqft|sft)\b", re.IGNORECASE)


def _safe_json_list(raw: str | None) -> list[str]:
    if not raw:
        return []
    try:
        parsed = json.loads(raw)
        return [str(x) for x in parsed] if isinstance(parsed, list) else []
    except json.JSONDecodeError:
        return []


def _criteria_snapshot(criteria: RequirementCriteria | None) -> dict:
    if criteria is None:
        return {}
    return {
        field: getattr(criteria, field)
        for field in (
            "property_category",
            "property_type",
            "transaction_type",
            "locality",
            "preferred_localities_json",
            "city",
            "min_budget",
            "max_budget",
            "bedrooms",
            "min_area_sqft",
            "furnishing",
            "preferences_json",
            "mandatory_fields_json",
            "missing_fields_json",
        )
    }


def _create_requirement_revision(
    db: Session,
    requirement: Requirement,
    revision_number: int,
    criteria: RequirementCriteria | None,
) -> RequirementRevision:
    revision = RequirementRevision(
        requirement_id=requirement.id,
        revision_number=revision_number,
        raw_text=requirement.raw_text,
        criteria_snapshot_json=json.dumps(
            _criteria_snapshot(criteria),
            sort_keys=True,
        ),
        ai_summary=requirement.ai_summary,
    )
    db.add(revision)
    requirement.current_revision_number = revision_number
    db.flush()
    return revision


def _criterion_value(criteria: RequirementCriteria | dict, field: str):
    if isinstance(criteria, dict):
        return criteria.get(field)
    return getattr(criteria, field, None)


def _criterion_preferred_localities(
    criteria: RequirementCriteria | dict,
) -> tuple[list[str], list[str]]:
    direct_value = _criterion_value(criteria, "preferred_localities")
    if isinstance(direct_value, list):
        values = direct_value
    else:
        stored_value = _criterion_value(criteria, "preferred_localities_json")
        values = []
        if isinstance(stored_value, str) and stored_value:
            try:
                parsed = json.loads(stored_value)
                if isinstance(parsed, list):
                    values = parsed
            except json.JSONDecodeError:
                values = []
        if not values:
            legacy_locality = _criterion_value(criteria, "locality")
            values = [legacy_locality] if legacy_locality else []
    return canonicalize_localities(values)


def _is_positive_integer(value) -> bool:
    return isinstance(value, int) and not isinstance(value, bool) and value > 0


def _number_variants(value: str) -> set[str]:
    digits = re.sub(r"\D", "", value)
    if not digits:
        return set()
    variants = {digits.lstrip("0") or "0"}
    if len(digits) == 12 and digits.startswith("91"):
        variants.add(digits[2:].lstrip("0") or "0")
    return variants


def _identifying_numbers(raw_text: str | None) -> set[str]:
    text = raw_text or ""
    identifying_numbers: set[str] = set()

    for pattern in (_PHONE_NUMBER_PATTERN, _IDENTIFYING_NUMBER_PATTERN):
        for match in pattern.finditer(text):
            identifying_numbers.update(_number_variants(match.group(0)))

    for match in _LONG_NUMBER_PATTERN.finditer(text):
        digits = re.sub(r"\D", "", match.group(0))
        if len(digits) < 8:
            continue
        context = text[max(0, match.start() - 24):match.end() + 24]
        if not (
            _CURRENCY_CONTEXT_PATTERN.search(context)
            or _AREA_CONTEXT_PATTERN.search(context)
        ):
            identifying_numbers.update(_number_variants(digits))

    return identifying_numbers


def _numeric_criterion_is_suspicious(
    field: str,
    value,
    identifying_numbers: set[str],
) -> bool:
    if not _is_positive_integer(value):
        return True
    if field in {"min_budget", "max_budget"} and value > 10_000_000_000:
        return True
    if field == "bedrooms" and value > 20:
        return True
    if field == "min_area_sqft" and value > 1_000_000:
        return True
    return str(value) in identifying_numbers


def _suspicious_numeric_fields(
    criteria: RequirementCriteria | dict,
    raw_text: str | None,
) -> set[str]:
    identifying_numbers = _identifying_numbers(raw_text)
    return {
        field
        for field in _NUMERIC_CRITERIA
        if _criterion_value(criteria, field) is not None
        and _numeric_criterion_is_suspicious(
            field,
            _criterion_value(criteria, field),
            identifying_numbers,
        )
    }


def _valid_criteria_value(field: str, criteria: RequirementCriteria | dict) -> bool:
    value = _criterion_value(criteria, field)
    if field == "property_category":
        return isinstance(value, str) and value.casefold() in {"residential", "commercial"}
    if field == "property_type":
        return isinstance(value, str) and value.casefold() in _PROPERTY_TYPE_LABELS
    if field == "transaction_type":
        return isinstance(value, str) and value.casefold() in {"sale", "rent"}
    if field == "locality":
        localities, invalid = _criterion_preferred_localities(criteria)
        return bool(localities) and not invalid
    if field in {"min_budget", "max_budget", "bedrooms", "min_area_sqft"}:
        return not _numeric_criterion_is_suspicious(field, value, set())
    if field == "furnishing":
        return isinstance(value, str) and value.casefold() in {
            "unfurnished",
            "semi_furnished",
            "furnished",
        }
    return False


def _validate_mandatory_criteria(
    criteria: dict,
    explicit_mandatory: list[str] | None = None,
    raw_text: str | None = None,
) -> tuple[bool, list[str], list[str], list[str]]:
    raw_mandatory = criteria.get("mandatory_fields")
    if not isinstance(raw_mandatory, list):
        raw_mandatory = []
    else:
        raw_mandatory = list(raw_mandatory)
    if explicit_mandatory:
        raw_mandatory.extend(explicit_mandatory)

    mandatory_fields: set[str] = {"property_category", "transaction_type"}
    unsupported_mandatory = False
    for field in raw_mandatory:
        if not isinstance(field, str):
            mandatory_fields.add(_UNSUPPORTED_MANDATORY_SENTINEL)
            unsupported_mandatory = True
            continue
        normalized = field.strip().casefold()
        if normalized == _UNSUPPORTED_MANDATORY_SENTINEL:
            mandatory_fields.add(_UNSUPPORTED_MANDATORY_SENTINEL)
            unsupported_mandatory = True
        elif normalized in _SUPPORTED_MANDATORY_FIELDS:
            mandatory_fields.add(normalized)
        else:
            mandatory_fields.add(_UNSUPPORTED_MANDATORY_SENTINEL)
            unsupported_mandatory = True

    raw_missing_fields = criteria.get("missing_fields")
    if not isinstance(raw_missing_fields, list):
        raw_missing_fields = []
    missing_fields = {
        field for field in raw_missing_fields
        if isinstance(field, str) and field
    }
    raw_questions = criteria.get("clarification_questions")
    if not isinstance(raw_questions, list):
        raw_questions = []
    clarification_questions = [
        question for question in raw_questions
        if isinstance(question, str) and question
    ]
    raw_preferred_localities = criteria.get("preferred_localities")
    if not isinstance(raw_preferred_localities, list) or not raw_preferred_localities:
        legacy_locality = criteria.get("locality")
        raw_preferred_localities = (
            [legacy_locality] if isinstance(legacy_locality, str) and legacy_locality else []
        )
    preferred_localities, invalid_preferred_localities = canonicalize_localities(
        raw_preferred_localities
    )
    raw_invalid_localities = criteria.get("invalid_preferred_localities")
    if isinstance(raw_invalid_localities, list):
        invalid_preferred_localities = list(
            dict.fromkeys([*invalid_preferred_localities, *raw_invalid_localities])
        )
    criteria["preferred_localities"] = preferred_localities
    criteria["locality"] = preferred_localities[0] if preferred_localities else None
    if preferred_localities:
        missing_fields.discard("locality")
        missing_fields.discard("preferred_localities")
    if invalid_preferred_localities:
        missing_fields.add("unsupported_preferred_localities")
        clarification_questions.append(
            "Some preferred locations are unsupported. Please select supported Bengaluru localities."
        )
    suspicious_fields = _suspicious_numeric_fields(criteria, raw_text)
    for field in suspicious_fields:
        criteria[field] = None
    missing_fields.update(suspicious_fields)
    if suspicious_fields:
        clarification_questions.append(
            "Some numeric criteria could not be validated. Please clarify the requested budget, bedrooms, or property area."
        )
    if _UNSUPPORTED_MANDATORY_SENTINEL in missing_fields:
        mandatory_fields.add(_UNSUPPORTED_MANDATORY_SENTINEL)
        unsupported_mandatory = True

    invalid_mandatory = {
        field for field in mandatory_fields
        if field in _SUPPORTED_MANDATORY_FIELDS
        and not _valid_criteria_value(field, criteria)
    }
    min_budget = criteria.get("min_budget")
    max_budget = criteria.get("max_budget")
    if (
        bool({"min_budget", "max_budget"} & mandatory_fields)
        and _is_positive_integer(min_budget)
        and _is_positive_integer(max_budget)
        and min_budget > max_budget
    ):
        invalid_mandatory.update({"min_budget", "max_budget"})

    missing_fields.update(invalid_mandatory)
    if unsupported_mandatory:
        missing_fields.add("unsupported_mandatory_criteria")
        clarification_questions.append(
            "Some mandatory criteria are unsupported. Submit a new requirement using supported fields."
        )
    for field in sorted(invalid_mandatory):
        clarification_questions.append(_MISSING_MANDATORY_QUESTION[field])

    criteria["mandatory_fields"] = sorted(mandatory_fields)
    criteria["missing_fields"] = sorted(missing_fields)
    criteria["clarification_questions"] = list(dict.fromkeys(clarification_questions))
    return (
        bool(
            invalid_mandatory
            or unsupported_mandatory
            or invalid_preferred_localities
        ),
        criteria["mandatory_fields"],
        criteria["missing_fields"],
        criteria["clarification_questions"],
    )


def _seller_match_details(
    match: PropertyMatch,
) -> tuple[str, list[str], list[str]]:
    revision = match.revision
    criteria = None
    if revision is not None:
        try:
            snapshot = json.loads(revision.criteria_snapshot_json)
            criteria = snapshot if isinstance(snapshot, dict) else None
        except json.JSONDecodeError:
            criteria = None
    if criteria is None:
        return (
            "Clarification required: match details are based on unavailable criteria.",
            [],
            [],
        )

    summary = _structured_requirement_summary(criteria, revision.raw_text)
    summary_parts = [
        part.strip()
        for part in summary.split(";")
        if part.strip() and not part.strip().startswith("Clarification required")
    ]
    if "Clarification required" in summary:
        core_criteria = [
            part for part in summary_parts
            if part.startswith("Property type:") or part.startswith("Transaction:")
        ]
        return (
            "Clarification required: match details are based on incomplete criteria.",
            core_criteria,
            ["Some criteria require clarification."],
        )
    if match.match_type == "exact":
        explanation = (
            "Exact match based on validated structured criteria."
            if not summary_parts
            else f"Exact match based on validated criteria: {'; '.join(summary_parts)}."
        )
        return explanation, summary_parts, []

    core_criteria = [
        part for part in summary_parts
        if part.startswith("Property type:") or part.startswith("Transaction:")
    ]
    return (
        "Close match: core property and transaction criteria are satisfied; "
        "one or more other validated criteria differ.",
        core_criteria,
        ["One or more validated criteria differ from the listing."],
    )


def _seller_safe_response(payload) -> JSONResponse:
    return JSONResponse(
        content=jsonable_encoder(payload, exclude=_SELLER_RESPONSE_EXCLUDE)
    )


def _structured_requirement_summary(
    criteria: RequirementCriteria | dict | None,
    raw_text: str | None = None,
) -> str:
    if criteria is None:
        return "Clarification required: structured buyer criteria are unavailable."

    parts: list[str] = []
    mandatory_fields = {
        field.strip().casefold()
        for field in _safe_json_list(_criterion_value(criteria, "mandatory_fields_json"))
    }
    unsupported_mandatory = bool(
        mandatory_fields - _SUPPORTED_MANDATORY_FIELDS
    )
    suspicious_fields = _suspicious_numeric_fields(criteria, raw_text)
    incomplete = (
        bool(_safe_json_list(_criterion_value(criteria, "missing_fields_json")))
        or unsupported_mandatory
        or bool(suspicious_fields)
        or any(
            not _valid_criteria_value(field, criteria)
            for field in mandatory_fields & _SUPPORTED_MANDATORY_FIELDS
        )
    )

    category = (_criterion_value(criteria, "property_category") or "").casefold()
    category_label = {"residential": "Residential", "commercial": "Commercial"}.get(category)
    if category_label:
        criterion_type = _criterion_value(criteria, "property_type")
        property_type = _PROPERTY_TYPE_LABELS.get((criterion_type or "").casefold())
        if criterion_type and property_type is None:
            incomplete = True
        parts.append(
            f"Property type: {category_label}"
            f"{f' {property_type}' if property_type else ''}"
        )
    else:
        incomplete = True

    transaction = (_criterion_value(criteria, "transaction_type") or "").casefold()
    transaction_label = {"sale": "Sale", "rent": "Rent"}.get(transaction)
    if transaction_label:
        parts.append(f"Transaction: {transaction_label}")
    else:
        incomplete = True

    preferred_localities, invalid_localities = _criterion_preferred_localities(criteria)
    city_value = _criterion_value(criteria, "city")
    city = "Bengaluru" if (city_value or "").casefold() in {"bengaluru", "bangalore"} else None
    locality_labels = [
        _NORMALIZED_LOCALITY_LABELS[normalize_locality(locality)]
        for locality in preferred_localities
        if normalize_locality(locality) in _NORMALIZED_LOCALITY_LABELS
    ]
    if locality_labels and not invalid_localities:
        parts.append(
            f"Preferred locations: {', '.join(locality_labels)}"
            + (f", {city}" if city else "")
        )
    else:
        incomplete = True
        if _criterion_value(criteria, "locality") or invalid_localities:
            parts.append("Preferred locations: clarification required")

    if city is None:
        incomplete = True

    min_budget = (
        _criterion_value(criteria, "min_budget")
        if _is_positive_integer(_criterion_value(criteria, "min_budget"))
        and "min_budget" not in suspicious_fields
        else None
    )
    max_budget = (
        _criterion_value(criteria, "max_budget")
        if _is_positive_integer(_criterion_value(criteria, "max_budget"))
        and "max_budget" not in suspicious_fields
        else None
    )
    if min_budget is not None and max_budget is not None:
        parts.append(f"Budget: ₹{min_budget:,}–₹{max_budget:,}")
    elif max_budget is not None:
        parts.append(f"Budget: up to ₹{max_budget:,}")
    elif min_budget is not None:
        parts.append(f"Budget: from ₹{min_budget:,}")
    else:
        incomplete = True
    if (
        min_budget is not None
        and max_budget is not None
        and min_budget > max_budget
    ):
        incomplete = True

    if (
        _is_positive_integer(_criterion_value(criteria, "bedrooms"))
        and "bedrooms" not in suspicious_fields
    ):
        parts.append(f"Bedrooms: {_criterion_value(criteria, 'bedrooms')} BHK")
    if (
        _is_positive_integer(_criterion_value(criteria, "min_area_sqft"))
        and "min_area_sqft" not in suspicious_fields
    ):
        parts.append(
            f"Minimum area: {_criterion_value(criteria, 'min_area_sqft'):,} sq ft"
        )

    furnishing = {
        "unfurnished": "unfurnished",
        "semi_furnished": "semi-furnished",
        "furnished": "furnished",
    }.get((_criterion_value(criteria, "furnishing") or "").casefold())
    if furnishing:
        parts.append(f"Furnishing: {furnishing}")

    preferences = [
        _PREFERENCE_LABELS[value.strip().casefold()]
        for value in _safe_json_list(_criterion_value(criteria, "preferences_json"))
        if value.strip().casefold() in _PREFERENCE_LABELS
    ]
    if preferences:
        parts.append(f"Preferences: {', '.join(dict.fromkeys(preferences))}")

    if incomplete:
        parts.append("Clarification required before this requirement is complete.")
    if not parts:
        return "Clarification required: structured buyer criteria are unavailable."
    return "; ".join(parts)


def serialize_match(db: Session, match: PropertyMatch, current_user: User) -> PropertyMatchOut:
    return _serialize_match(db, match, current_user)


def _serialize_match(
    db: Session,
    match: PropertyMatch,
    current_user: User,
    *,
    seller_view: bool | None = None,
) -> PropertyMatchOut:
    if seller_view is None:
        seller_view = current_user.role in SELLER_ROLES
    prop_out = serialize_property_for_user(db, match.property, current_user, specific_match=match)
    disclosure_out = None
    if match.disclosure is not None:
        disclosure_out = DisclosureOut(
            id=match.disclosure.id,
            match_id=match.disclosure.match_id,
            revision_number=match.revision.revision_number,
            property_id=match.disclosure.property_id,
            customer_id=(
                None
                if seller_view
                else match.disclosure.customer_id
            ),
            approved_by_user_id=match.disclosure.approved_by_user_id,
            is_disclosed=match.disclosure.is_disclosed,
            approved_fields=_safe_json_list(match.disclosure.approved_fields_json),
            disclaimer=match.disclosure.disclaimer,
            approved_at=match.disclosure.approved_at,
            revoked_at=match.disclosure.revoked_at,
        )

    responses_out = [
        SellerResponseOut(
            id=r.id,
            match_id=r.match_id,
            revision_number=match.revision.revision_number,
            responder_id=r.responder_id,
            decision=r.decision,
            notes=r.notes,
            clarification_prompt=r.clarification_prompt,
            approved_fields=_safe_json_list(r.approved_fields_json),
            responded_at=r.responded_at,
        )
        for r in sorted(match.responses, key=lambda x: x.responded_at, reverse=True)
    ]

    customer_alias = None
    req_summary = None
    explanation = match.explanation
    matched_criteria = _safe_json_list(match.matched_criteria_json)
    mismatched_criteria = _safe_json_list(match.mismatched_criteria_json)
    if match.requirement is not None:
        if seller_view:
            revision = match.revision
            criteria = None
            if revision is not None:
                try:
                    snapshot = json.loads(revision.criteria_snapshot_json)
                    criteria = snapshot if isinstance(snapshot, dict) else None
                except json.JSONDecodeError:
                    criteria = None
            req_summary = _structured_requirement_summary(
                criteria,
                revision.raw_text if revision is not None else None,
            )
            explanation, matched_criteria, mismatched_criteria = _seller_match_details(match)
        else:
            revision = match.revision
            if (
                revision is not None
                and revision.revision_number
                != match.requirement.current_revision_number
            ):
                req_summary = revision.ai_summary or revision.raw_text[:160]
            else:
                req_summary = (
                    match.requirement.ai_summary
                    or match.requirement.raw_text[:160]
                )
        if (
            not seller_view
            and match.requirement.customer is not None
        ):
            first_name = match.requirement.customer.full_name.split()[0]
            customer_alias = f"{first_name} ({match.requirement.customer.role}, ID #{match.requirement.customer_id})"

    return PropertyMatchOut(
        id=match.id,
        requirement_id=match.requirement_id,
        revision_number=match.revision.revision_number,
        property_id=match.property_id,
        match_type=match.match_type,  # type: ignore[arg-type]
        score=match.score,
        explanation=explanation,
        matched_criteria=matched_criteria,
        mismatched_criteria=mismatched_criteria,
        status=match.status,
        property=prop_out,
        disclosure=disclosure_out,
        responses=responses_out,
        customer_alias=customer_alias,
        requirement_summary=req_summary,
        created_at=match.created_at,
    )


def serialize_match_response(
    db: Session,
    match: PropertyMatch,
    current_user: User,
    *,
    seller_view: bool | None = None,
):
    is_seller_view = (
        current_user.role in SELLER_ROLES if seller_view is None else seller_view
    )
    result = _serialize_match(
        db, match, current_user, seller_view=is_seller_view
    )
    return _seller_safe_response(result) if is_seller_view else result


def serialize_match_list_response(
    db: Session,
    matches: list[PropertyMatch],
    current_user: User,
    *,
    seller_view: bool | None = None,
):
    is_seller_view = (
        current_user.role in SELLER_ROLES if seller_view is None else seller_view
    )
    results = [
        _serialize_match(db, match, current_user, seller_view=is_seller_view)
        for match in matches
    ]
    return _seller_safe_response(results) if is_seller_view else results


def serialize_requirement(db: Session, req: Requirement, current_user: User) -> RequirementOut:
    criteria_out = None
    if req.criteria is not None:
        criteria_out = RequirementCriteriaOut(
            property_category=req.criteria.property_category,
            property_type=req.criteria.property_type,
            transaction_type=req.criteria.transaction_type,
            locality=req.criteria.locality,
            preferred_localities=_criterion_preferred_localities(req.criteria)[0],
            city=req.criteria.city,
            min_budget=req.criteria.min_budget,
            max_budget=req.criteria.max_budget,
            bedrooms=req.criteria.bedrooms,
            min_area_sqft=req.criteria.min_area_sqft,
            furnishing=req.criteria.furnishing,
            preferences=_safe_json_list(req.criteria.preferences_json),
            mandatory_fields=_safe_json_list(req.criteria.mandatory_fields_json),
            missing_fields=_safe_json_list(req.criteria.missing_fields_json),
        )

    matches_by_property: dict[int, PropertyMatch] = {}
    for match in req.matches:
        if (
            match.status == SUPERSEDED_MATCH_STATUS
            or match.revision.requirement_id != req.id
            or match.revision.revision_number != req.current_revision_number
        ):
            continue
        current = matches_by_property.get(match.property_id)
        rank = (0 if match.match_type == "exact" else 1, -match.score)
        if current is None:
            matches_by_property[match.property_id] = match
            continue
        current_rank = (0 if current.match_type == "exact" else 1, -current.score)
        if rank < current_rank:
            matches_by_property[match.property_id] = match

    ordered_matches = sorted(
        matches_by_property.values(),
        key=lambda m: (0 if m.match_type == "exact" else 1, -m.score, m.property_id),
    )
    return RequirementOut(
        id=req.id,
        customer_id=req.customer_id,
        current_revision_number=req.current_revision_number,
        raw_text=req.raw_text,
        status=req.status,
        clarification_questions=_safe_json_list(req.clarification_questions_json),
        ai_summary=req.ai_summary,
        criteria=criteria_out,
        matches=[serialize_match(db, m, current_user) for m in ordered_matches],
        created_at=req.created_at,
    )


@router.post("", response_model=RequirementOut, status_code=status.HTTP_201_CREATED)
def submit_requirement(
    payload: RequirementCreateRequest,
    current_user: User = Depends(require_roles(*CUSTOMER_ROLES)),
    db: Session = Depends(get_db),
) -> RequirementOut:
    """Analyze natural-language requirement, validate criteria, and generate exact/close matches."""
    coordinated = coordinator.dispatch(
        db,
        user=current_user,
        task_type="match_requirements",
        message=payload.raw_text,
        explicit_mandatory=payload.mandatory_fields,
        preferred_localities=payload.preferred_localities,
        commit_activity=False,
        activity_input_summary=payload.raw_text[:250],
        activity_output_summary="Requirement criteria analyzed; matching follows validation.",
    )
    analysis = coordinated["result"]
    crit_data = analysis["criteria"]
    mandatory_invalid, _, missing_fields, clarification_questions = (
        _validate_mandatory_criteria(
            crit_data,
            payload.mandatory_fields,
            payload.raw_text,
        )
    )

    needs_clarification = mandatory_invalid

    req = Requirement(
        customer_id=current_user.id,
        raw_text=payload.raw_text.strip(),
        status="needs_clarification" if needs_clarification else "open",
        clarification_questions_json=json.dumps(clarification_questions),
        ai_summary=analysis["ai_summary"],
    )
    db.add(req)
    db.flush()

    criteria_row = RequirementCriteria(
        requirement_id=req.id,
        property_category=crit_data.get("property_category"),
        property_type=crit_data.get("property_type"),
        transaction_type=crit_data.get("transaction_type"),
        locality=crit_data.get("locality"),
        preferred_localities_json=json.dumps(crit_data.get("preferred_localities", [])),
        city=crit_data.get("city") or "Bengaluru",
        min_budget=crit_data.get("min_budget"),
        max_budget=crit_data.get("max_budget"),
        bedrooms=crit_data.get("bedrooms"),
        min_area_sqft=crit_data.get("min_area_sqft"),
        furnishing=crit_data.get("furnishing"),
        preferences_json=json.dumps(crit_data.get("preferences", [])),
        mandatory_fields_json=json.dumps(crit_data.get("mandatory_fields", [])),
        missing_fields_json=json.dumps(missing_fields),
    )
    db.add(criteria_row)
    db.flush()
    _create_requirement_revision(db, req, 1, criteria_row)

    db.refresh(req)

    matches_created = 0
    if not needs_clarification:
        matches = coordinator.match_requirement(db, req)
        matches_created = len(matches)

    record_audit_log(
        db,
        actor_user_id=current_user.id,
        actor_role=current_user.role,
        action="requirement_submitted",
        resource_type="requirement",
        resource_id=req.id,
        details={"matches_generated": matches_created, "needs_clarification": needs_clarification},
    )
    db.commit()

    full_req = (
        db.execute(
            select(Requirement)
            .options(
                joinedload(Requirement.criteria),
                joinedload(Requirement.matches).joinedload(PropertyMatch.property),
                joinedload(Requirement.matches).joinedload(PropertyMatch.revision),
                joinedload(Requirement.matches).joinedload(PropertyMatch.disclosure),
                joinedload(Requirement.matches).joinedload(PropertyMatch.responses),
            )
            .where(Requirement.id == req.id)
        )
        .unique()
        .scalar_one()
    )
    return serialize_requirement(db, full_req, current_user)


@router.get("", response_model=list[RequirementOut])
def list_my_requirements(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[RequirementOut]:
    """List requirements submitted by the authenticated customer (or all for admin)."""
    stmt = (
        select(Requirement)
        .options(
            joinedload(Requirement.criteria),
            joinedload(Requirement.matches).joinedload(PropertyMatch.property),
            joinedload(Requirement.matches).joinedload(PropertyMatch.revision),
            joinedload(Requirement.matches).joinedload(PropertyMatch.disclosure),
            joinedload(Requirement.matches).joinedload(PropertyMatch.responses),
        )
        .order_by(Requirement.created_at.desc())
    )
    if current_user.role != "admin":
        stmt = stmt.where(Requirement.customer_id == current_user.id)

    reqs = db.scalars(stmt).unique().all()
    return [serialize_requirement(db, r, current_user) for r in reqs]


@router.get("/{requirement_id}", response_model=RequirementOut)
def get_requirement(
    requirement_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> RequirementOut:
    req = (
        db.execute(
            select(Requirement)
            .options(
                joinedload(Requirement.criteria),
                joinedload(Requirement.matches).joinedload(PropertyMatch.property),
                joinedload(Requirement.matches).joinedload(PropertyMatch.revision),
                joinedload(Requirement.matches).joinedload(PropertyMatch.disclosure),
                joinedload(Requirement.matches).joinedload(PropertyMatch.responses),
            )
            .where(Requirement.id == requirement_id)
        )
        .unique()
        .scalar_one_or_none()
    )
    if req is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Requirement not found.")
    if current_user.role != "admin" and req.customer_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied.")
    return serialize_requirement(db, req, current_user)


@router.post("/{requirement_id}/clarify", response_model=RequirementOut)
def clarify_requirement(
    requirement_id: int,
    payload: CustomerClarificationRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> RequirementOut:
    """Append customer clarification details, re-extract criteria, and rerun matching."""
    req = db.scalar(
        select(Requirement).options(joinedload(Requirement.criteria)).where(Requirement.id == requirement_id)
    )
    if req is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Requirement not found.")
    if current_user.role != "admin" and req.customer_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied.")

    combined_text = f"{req.raw_text}\nClarification: {payload.additional_details.strip()}"
    existing_mandatory = (
        _safe_json_list(req.criteria.mandatory_fields_json) if req.criteria else None
    )
    coordinated = coordinator.dispatch(
        db,
        user=current_user,
        task_type="match_requirements",
        message=combined_text,
        explicit_mandatory=existing_mandatory,
        preferred_localities=payload.preferred_localities,
        commit_activity=False,
        activity_input_summary=combined_text[:250],
        activity_output_summary="Requirement clarification analyzed; matching follows validation.",
    )
    analysis = coordinated["result"]
    crit_data = analysis["criteria"]
    mandatory_invalid, mandatory_fields, missing_fields, clarification_questions = (
        _validate_mandatory_criteria(
            crit_data,
            existing_mandatory,
            combined_text,
        )
    )

    req.raw_text = combined_text
    req.ai_summary = analysis["ai_summary"]
    req.clarification_questions_json = json.dumps(clarification_questions)
    req.status = "needs_clarification" if mandatory_invalid else "open"

    if req.criteria is not None:
        req.criteria.property_category = crit_data.get("property_category")
        req.criteria.property_type = crit_data.get("property_type")
        req.criteria.transaction_type = crit_data.get("transaction_type")
        req.criteria.locality = crit_data.get("locality")
        req.criteria.preferred_localities_json = json.dumps(
            crit_data.get("preferred_localities", [])
        )
        req.criteria.min_budget = crit_data.get("min_budget")
        req.criteria.max_budget = crit_data.get("max_budget")
        req.criteria.bedrooms = crit_data.get("bedrooms")
        req.criteria.min_area_sqft = crit_data.get("min_area_sqft")
        req.criteria.furnishing = crit_data.get("furnishing")
        req.criteria.preferences_json = json.dumps(crit_data.get("preferences", []))
        req.criteria.mandatory_fields_json = json.dumps(mandatory_fields)
        req.criteria.missing_fields_json = json.dumps(missing_fields)

    db.flush()
    next_revision_number = req.current_revision_number + 1
    _create_requirement_revision(
        db,
        req,
        next_revision_number,
        req.criteria,
    )
    supersede_requirement_matches(db, req)
    if not mandatory_invalid:
        coordinator.match_requirement(db, req)

    record_audit_log(
        db,
        actor_user_id=current_user.id,
        actor_role=current_user.role,
        action="requirement_clarified",
        resource_type="requirement",
        resource_id=req.id,
    )
    db.commit()

    return get_requirement(requirement_id, current_user, db)

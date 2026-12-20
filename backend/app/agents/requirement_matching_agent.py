"""Agent 1: Property Requirement Matching Agent."""

import json
import re
from typing import Any

from app.agents.gemini_client import generate_with_gemini
from app.services.localities import (
    BENGALURU_LOCALITIES,
    canonicalize_localities,
    extract_known_localities,
    extract_unsupported_locality_mentions,
)

KNOWN_BENGALURU_LOCALITIES = list(BENGALURU_LOCALITIES)
COMMERCIAL_OFFICE_OR_INDUSTRIAL = "commercial_office_or_industrial"


def _parse_indian_amount(raw_num: str, unit: str | None) -> int:
    value = float(raw_num.replace(",", "").strip())
    u = (unit or "").strip().lower()
    if u in {"cr", "crore", "crores"}:
        return int(value * 10_000_000)
    if u in {"l", "lac", "lakh", "lakhs"}:
        return int(value * 100_000)
    if u in {"k", "thousand"}:
        return int(value * 1_000)
    return int(value)


def _deterministic_extract(raw_text: str) -> dict[str, Any]:
    text = raw_text.strip()
    lower = text.lower()

    # Transaction type
    transaction_type: str | None = None
    if any(w in lower for w in ("rent", "rental", "lease", "monthly", "tenant", "to let")):
        transaction_type = "rent"
    elif any(w in lower for w in ("buy", "purchase", "sale", "sell", "own")):
        transaction_type = "sale"

    # Property category and type
    property_category: str | None = None
    property_type: str | None = None
    has_industrial_type = any(
        word in lower for word in ("industrial", "warehouse", "factory", "manufacturing")
    )
    has_office_type = any(
        word in lower for word in ("office", "workspace", "coworking")
    )
    if has_industrial_type and has_office_type and re.search(
        r"\b(?:or|and|either|both)\b", lower
    ):
        property_category = "commercial"
        property_type = COMMERCIAL_OFFICE_OR_INDUSTRIAL
    elif has_industrial_type:
        property_category = "commercial"
        property_type = "commercial_industrial"
    elif has_office_type:
        property_category = "commercial"
        property_type = "commercial_office"
    elif any(w in lower for w in ("retail", "shop", "showroom", "storefront")):
        property_category = "commercial"
        property_type = "commercial_retail"
    elif "commercial" in lower:
        property_category = "commercial"
    elif "villa" in lower:
        property_category = "residential"
        property_type = "villa"
    elif any(w in lower for w in ("independent house", "house", "bungalow")):
        property_category = "residential"
        property_type = "independent_house"
    elif any(w in lower for w in ("apartment", "flat", "bhk", "residential")):
        property_category = "residential"
        property_type = "residential_apartment"

    preferred_localities = extract_known_localities(text)
    invalid_preferred_localities = extract_unsupported_locality_mentions(text)

    # Bedrooms
    bedrooms: int | None = None
    bhk_match = re.search(r"(\d+)\s*[-]?\s*(?:bhk|bed|bedroom|bedrooms)", lower)
    if bhk_match:
        bedrooms = int(bhk_match.group(1))

    # Furnishing
    furnishing: str | None = None
    if "semi-furnished" in lower or "semi furnished" in lower:
        furnishing = "semi_furnished"
    elif "unfurnished" in lower:
        furnishing = "unfurnished"
    elif "furnished" in lower:
        furnishing = "furnished"

    # Area
    min_area_sqft: int | None = None
    area_match = re.search(r"(\d[\d,]*)\s*(?:sq\.?\s*ft|sqft|sft)", lower)
    if area_match:
        min_area_sqft = int(area_match.group(1).replace(",", ""))

    # Budget extraction (handles "between ₹20,000 and ₹30,000", "20k to 30k", "under 1.5 Cr", etc.)
    min_budget: int | None = None
    max_budget: int | None = None

    range_match = re.search(
        r"(?:between|from)?\s*(?:rs\.?|inr|₹)?\s*(\d+(?:[.,]\d+)?(?:,\d+)*)\s*(cr|crores?|l|lac|lakhs?|k|thousand)?\s*(?:to|and|-|–)\s*(?:rs\.?|inr|₹)?\s*(\d+(?:[.,]\d+)?(?:,\d+)*)\s*(cr|crores?|l|lac|lakhs?|k|thousand)?",
        lower,
    )
    if range_match:
        num1, u1, num2, u2 = range_match.groups()
        # If u1 omitted but u2 present (e.g. "20 to 30k" or "1 to 1.5 Cr")
        effective_u1 = u1 or u2
        v1 = _parse_indian_amount(num1, effective_u1)
        v2 = _parse_indian_amount(num2, u2)
        min_budget, max_budget = min(v1, v2), max(v1, v2)
    else:
        single_max = re.search(
            r"(?:under|below|max|maximum|upto|up to|budget(?:\s+of)?)\s*(?:rs\.?|inr|₹)?\s*(\d+(?:[.,]\d+)?(?:,\d+)*)\s*(cr|crores?|l|lac|lakhs?|k|thousand)?",
            lower,
        )
        if single_max:
            val = _parse_indian_amount(single_max.group(1), single_max.group(2))
            max_budget = val
        else:
            any_amount = re.search(
                r"(?:₹|rs\.?|inr)\s*(\d+(?:[.,]\d+)?(?:,\d+)*)\s*(cr|crores?|l|lac|lakhs?|k|thousand)?",
                lower,
            )
            if any_amount:
                val = _parse_indian_amount(any_amount.group(1), any_amount.group(2))
                max_budget = val

    # Soft preferences
    preferences: list[str] = []
    for kw in ("parking", "metro", "gym", "lift", "security", "balcony", "power backup", "garden"):
        if kw in lower:
            preferences.append(kw)

    return {
        "property_category": property_category,
        "property_type": property_type,
        "transaction_type": transaction_type,
        "locality": preferred_localities[0] if preferred_localities else None,
        "preferred_localities": preferred_localities,
        "invalid_preferred_localities": invalid_preferred_localities,
        "city": "Bengaluru",
        "min_budget": min_budget,
        "max_budget": max_budget,
        "bedrooms": bedrooms,
        "min_area_sqft": min_area_sqft,
        "furnishing": furnishing,
        "preferences": preferences,
    }


def analyze_requirement(
    raw_text: str,
    explicit_mandatory: list[str] | None = None,
    preferred_localities: list[str] | None = None,
) -> dict[str, Any]:
    """Extract structured criteria via Gemini (if configured) + deterministic validation."""
    extracted = _deterministic_extract(raw_text)
    provider = "deterministic_fallback"
    model_name: str | None = None
    error_message: str | None = None

    prompt = (
        "Extract structured Bengaluru real estate criteria from this requirement as strict JSON ONLY "
        "with keys: property_category ('residential'|'commercial'|null), "
        "property_type ('residential_apartment'|'independent_house'|'villa'|"
        "'commercial_office'|'commercial_retail'|'commercial_industrial'|"
        "'commercial_building'|'commercial_office_or_industrial'|null), "
        "transaction_type ('sale'|'rent'|null), locality (string|null), "
        "preferred_localities (list of Bengaluru locality names), min_budget (int INR|null), "
        "max_budget (int INR|null), bedrooms (int|null), min_area_sqft (int|null), "
        "furnishing ('unfurnished'|'semi_furnished'|'furnished'|null), preferences (list[str]).\n\n"
        f"Requirement: {raw_text}"
    )
    gem = generate_with_gemini(
        prompt,
        system_instruction="You extract real estate criteria for Bengaluru properties as valid JSON only.",
    )
    if gem.ok and gem.text:
        cleaned = gem.text.strip().removeprefix("```json").removeprefix("```").removesuffix("```").strip()
        try:
            parsed = json.loads(cleaned)
            if isinstance(parsed, dict):
                for key in (
                    "property_category",
                    "property_type",
                    "transaction_type",
                    "locality",
                    "min_budget",
                    "max_budget",
                    "bedrooms",
                    "min_area_sqft",
                    "furnishing",
                ):
                    if parsed.get(key) is not None:
                        if (
                            key == "property_type"
                            and extracted.get("property_type")
                            in {
                                "commercial_office",
                                "commercial_retail",
                                "commercial_industrial",
                                COMMERCIAL_OFFICE_OR_INDUSTRIAL,
                            }
                        ):
                            continue
                        extracted[key] = parsed[key]
                if isinstance(parsed.get("preferences"), list) and parsed["preferences"]:
                    extracted["preferences"] = [str(p) for p in parsed["preferences"]]
                parsed_localities = parsed.get("preferred_localities")
                if isinstance(parsed_localities, list):
                    extracted["preferred_localities"] = [
                        *extracted["preferred_localities"],
                        *parsed_localities,
                    ]
                elif isinstance(parsed.get("locality"), str):
                    extracted["preferred_localities"] = [
                        *extracted["preferred_localities"],
                        parsed["locality"],
                    ]
                provider = gem.provider
                model_name = gem.model_name
        except json.JSONDecodeError:
            error_message = "Gemini response was not valid JSON; used deterministic parser."
    else:
        error_message = gem.error_message

    if preferred_localities is not None:
        normalized_localities, invalid_localities = canonicalize_localities(
            preferred_localities
        )
    else:
        normalized_localities, invalid_localities = canonicalize_localities(
            extracted.get("preferred_localities", [])
        )
        invalid_localities = list(
            dict.fromkeys(
                [
                    *invalid_localities,
                    *extracted.get("invalid_preferred_localities", []),
                ]
            )
        )
    extracted["preferred_localities"] = normalized_localities
    extracted["invalid_preferred_localities"] = invalid_localities
    extracted["locality"] = normalized_localities[0] if normalized_localities else None

    # Validate essential fields
    missing_fields: list[str] = []
    clarification_questions: list[str] = []

    if not extracted.get("transaction_type"):
        missing_fields.append("transaction_type")
        clarification_questions.append("Are you looking to rent or buy this property?")
    if not extracted.get("property_category"):
        missing_fields.append("property_category")
        clarification_questions.append("Do you need a residential or a commercial property?")
    if not normalized_localities and not invalid_localities:
        missing_fields.append("locality")
        clarification_questions.append(
            "Which Bengaluru locality or localities do you prefer (e.g., Whitefield, Indiranagar, Koramangala, HSR Layout)?"
        )
    if invalid_localities:
        missing_fields.append("preferred_localities")
        clarification_questions.append(
            "Some preferred locations are unsupported. Please select supported Bengaluru localities."
        )
    if extracted.get("max_budget") is None and extracted.get("min_budget") is None:
        missing_fields.append("budget")
        clarification_questions.append("What is your target budget range in INR (₹)?")

    mandatory = sorted(
        set(["transaction_type", "property_category"]) | set(explicit_mandatory or [])
    )
    extracted["mandatory_fields"] = mandatory
    extracted["missing_fields"] = missing_fields
    extracted["clarification_questions"] = clarification_questions

    summary_parts = [
        extracted.get("property_category") or "unspecified-category",
        extracted.get("property_type") or "",
        f"for {extracted['transaction_type']}" if extracted.get("transaction_type") else "",
        (
            f"in {', '.join(normalized_localities)}"
            if normalized_localities
            else "in Bengaluru"
        ),
    ]
    if extracted.get("bedrooms") is not None:
        summary_parts.insert(0, f"{extracted['bedrooms']} BHK")
    if extracted.get("max_budget") is not None:
        if extracted.get("min_budget") is not None:
            summary_parts.append(
                f"budget ₹{extracted['min_budget']:,}–₹{extracted['max_budget']:,}"
            )
        else:
            summary_parts.append(f"up to ₹{extracted['max_budget']:,}")

    return {
        "criteria": extracted,
        "ai_summary": " ".join(part for part in summary_parts if part).strip(),
        "provider": provider,
        "model_name": model_name,
        "latency_ms": gem.latency_ms,
        "error_message": error_message,
    }

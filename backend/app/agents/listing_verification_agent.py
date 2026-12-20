"""Agent 2: Listing Verification Agent (advisory quality & duplicate checks only)."""

from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.agents.gemini_client import generate_with_gemini
from app.db.models import Property

LEGAL_DISCLAIMER = (
    "Advisory AI verification check only. Automated completeness and duplicate checks "
    "never prove legal ownership, RERA registration, or title authenticity."
)


def verify_listing(db: Session, prop: Property) -> dict[str, Any]:
    """Run deterministic completeness/consistency/duplicate checks plus optional Gemini review."""
    warnings: list[str] = []
    missing_fields: list[str] = []

    if len(prop.description.strip()) < 40:
        missing_fields.append("detailed_description")
        warnings.append("Listing description is very short; add layout, connectivity, and condition details.")
    if not prop.landmark:
        missing_fields.append("landmark")
        warnings.append("Missing approximate public landmark (helpful before seller approval unlocks full address).")
    if prop.transaction_type == "rent" and prop.security_deposit is None:
        missing_fields.append("security_deposit")
        warnings.append("Rental listing does not specify expected security deposit.")
    if prop.property_category == "residential" and (prop.bedrooms is None or prop.bedrooms == 0):
        warnings.append("Residential listing specifies 0 or missing bedrooms.")
    if prop.is_sample_data:
        warnings.append("Marked as fictional sample demonstration data — not a real verified Bengaluru property.")

    # Basic Bengaluru price/sqft sanity check
    price_per_sqft = prop.price / max(1, prop.area_sqft)
    if prop.transaction_type == "sale" and (price_per_sqft < 1500 or price_per_sqft > 60000):
        warnings.append(
            f"Sale rate (~₹{price_per_sqft:,.0f}/sq.ft) is outside typical Bengaluru bands; double-check price or area."
        )
    if prop.transaction_type == "rent" and (price_per_sqft < 8 or price_per_sqft > 400):
        warnings.append(
            f"Monthly rent rate (~₹{price_per_sqft:,.0f}/sq.ft) looks unusual; verify rent or area."
        )

    # Duplicate check against other listings in same locality & transaction type
    similar = db.scalars(
        select(Property).where(
            Property.id != prop.id,
            Property.locality == prop.locality,
            Property.transaction_type == prop.transaction_type,
            Property.area_sqft == prop.area_sqft,
            Property.price == prop.price,
        )
    ).all()
    if similar:
        warnings.append(
            f"Potential duplicate detected: matches locality, transaction type, area, and price of listing #{similar[0].id}."
        )

    completeness_score = max(40, 100 - len(missing_fields) * 15 - len(warnings) * 5)

    gemini_notes: str | None = None
    gem = generate_with_gemini(
        f"Review this Bengaluru real estate listing for completeness and clarity in 3 concise bullet points. "
        f"Never claim legal ownership verification.\n"
        f"Title: {prop.title}\nCategory: {prop.property_category}\nTransaction: {prop.transaction_type}\n"
        f"Locality: {prop.locality}\nPrice: ₹{prop.price:,}\nArea: {prop.area_sqft} sq.ft\n"
        f"Existing deterministic warnings: {warnings}",
        system_instruction="You are a cautious real estate listing quality checker in Bengaluru.",
    )
    if gem.ok:
        gemini_notes = gem.text

    return {
        "property_id": prop.id,
        "completeness_score": completeness_score,
        "missing_fields": missing_fields,
        "warnings": warnings,
        "gemini_review": gemini_notes,
        "provider": gem.provider,
        "model_name": gem.model_name,
        "latency_ms": gem.latency_ms,
        "error_message": gem.error_message,
        "disclaimer": LEGAL_DISCLAIMER,
    }

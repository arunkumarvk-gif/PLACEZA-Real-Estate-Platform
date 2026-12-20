"""Agent 3: Price Analysis Agent (indicative comparison only)."""

from statistics import mean
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.agents.gemini_client import generate_with_gemini
from app.db.models import Property

VALUATION_DISCLAIMER = (
    "Indicative comparison based solely on available PLACEZA listings. "
    "This is NOT a certified or professional property valuation."
)


def analyze_property_price(db: Session, prop: Property) -> dict[str, Any]:
    """Compare a property against similar Bengaluru listings in SQLite."""
    peers = db.scalars(
        select(Property).where(
            Property.id != prop.id,
            Property.listing_status == "active",
            Property.property_category == prop.property_category,
            Property.transaction_type == prop.transaction_type,
        )
    ).all()

    same_locality_peers = [p for p in peers if p.locality.lower() == prop.locality.lower()]
    comparable_pool = same_locality_peers or peers

    prop_ppsf = round(prop.price / max(1, prop.area_sqft), 2)
    if comparable_pool:
        avg_price = round(mean(p.price for p in comparable_pool), 2)
        avg_ppsf = round(mean(p.price / max(1, p.area_sqft) for p in comparable_pool), 2)
        min_price = min(p.price for p in comparable_pool)
        max_price = max(p.price for p in comparable_pool)
        diff_pct = round(((prop.price - avg_price) / avg_price) * 100, 1) if avg_price else 0.0
        positioning = (
            "above comparable average"
            if diff_pct > 10
            else ("below comparable average" if diff_pct < -10 else "aligned with comparable average")
        )
    else:
        avg_price = float(prop.price)
        avg_ppsf = prop_ppsf
        min_price = prop.price
        max_price = prop.price
        diff_pct = 0.0
        positioning = "insufficient peer listings for comparison"

    insight = (
        f"Listing price ₹{prop.price:,} (₹{prop_ppsf:,.0f}/sq.ft) is {positioning} "
        f"across {len(comparable_pool)} comparable {prop.property_category} {prop.transaction_type} listing(s) "
        f"(avg ₹{avg_price:,.0f})."
    )

    gem = generate_with_gemini(
        f"Provide a brief 2-3 sentence indicative pricing commentary for a Bengaluru {prop.property_category} "
        f"{prop.transaction_type} listing in {prop.locality} priced at ₹{prop.price:,} for {prop.area_sqft} sq.ft. "
        f"Comparable stats: {insight}. Explicitly state it is an indicative estimate, not a professional valuation.",
        system_instruction="You provide concise, cautious indicative real estate pricing commentary for Bengaluru.",
    )

    return {
        "property_id": prop.id,
        "locality": prop.locality,
        "transaction_type": prop.transaction_type,
        "listing_price": prop.price,
        "price_per_sqft": prop_ppsf,
        "comparable_count": len(comparable_pool),
        "same_locality_count": len(same_locality_peers),
        "comparable_avg_price": avg_price,
        "comparable_avg_price_per_sqft": avg_ppsf,
        "comparable_min_price": min_price,
        "comparable_max_price": max_price,
        "variance_percent": diff_pct,
        "positioning": positioning,
        "narrative": gem.text if gem.ok and gem.text else insight,
        "provider": gem.provider,
        "model_name": gem.model_name,
        "latency_ms": gem.latency_ms,
        "error_message": gem.error_message,
        "disclaimer": VALUATION_DISCLAIMER,
    }

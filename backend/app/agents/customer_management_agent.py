"""Agent 5: Customer Management Agent (enquiry tracking & follow-up summaries)."""

from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.agents.gemini_client import generate_with_gemini
from app.db.models import Enquiry, Property, User
from app.services.privacy import redact_personal_information


def summarize_user_enquiries(db: Session, user: User) -> dict[str, Any]:
    """Summarize active enquiries and follow-up actions for the authenticated user."""
    if user.role in {"buyer", "tenant"}:
        enquiries = db.scalars(
            select(Enquiry)
            .options(joinedload(Enquiry.customer))
            .where(Enquiry.customer_id == user.id)
            .order_by(Enquiry.created_at.desc())
        ).all()
    elif user.role == "admin":
        enquiries = db.scalars(
            select(Enquiry)
            .options(joinedload(Enquiry.customer))
            .order_by(Enquiry.created_at.desc())
            .limit(30)
        ).all()
    else:
        owned_prop_ids = db.scalars(
            select(Property.id).where(
                (Property.owner_id == user.id) | (Property.managed_by_broker_id == user.id)
            )
        ).all()
        enquiries = (
            db.scalars(
                select(Enquiry)
                .options(joinedload(Enquiry.customer))
                .where(Enquiry.property_id.in_(owned_prop_ids))
                .order_by(Enquiry.created_at.desc())
            ).all()
            if owned_prop_ids
            else []
        )

    counts: dict[str, int] = {}
    for enq in enquiries:
        counts[enq.status] = counts.get(enq.status, 0) + 1

    open_items = []
    for enquiry in enquiries:
        if enquiry.status not in {"open", "in_progress", "clarification_sent"}:
            continue
        subject = enquiry.subject
        if user.role in {"seller", "landlord", "broker"}:
            known_values = []
            if enquiry.customer is not None:
                known_values = [
                    enquiry.customer.email or "",
                    enquiry.customer.phone or "",
                    *enquiry.customer.full_name.partition("(")[0].split(),
                ]
            subject = redact_personal_information(
                subject,
                known_values=known_values,
            ) or ""
        open_items.append(f"Enquiry #{enquiry.id} ({enquiry.status}): {subject}")
        if len(open_items) == 8:
            break

    deterministic_summary = (
        f"Total enquiries: {len(enquiries)}. Status breakdown: {counts or {'none': 0}}. "
        + (f"Pending items: {'; '.join(open_items)}" if open_items else "No open follow-ups.")
    )

    gem = generate_with_gemini(
        f"Provide a brief 2-3 sentence action summary for a {user.role} managing these real estate enquiries "
        f"(never reveal private contact details):\n{deterministic_summary}",
        system_instruction="You summarize customer enquiry queues concisely and politely.",
    )

    return {
        "total_enquiries": len(enquiries),
        "status_breakdown": counts,
        "pending_items": open_items,
        "summary": gem.text if gem.ok and gem.text else deterministic_summary,
        "provider": gem.provider,
        "model_name": gem.model_name,
        "latency_ms": gem.latency_ms,
        "error_message": gem.error_message,
    }

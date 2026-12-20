"""Agent 6: Real Estate Assistant Agent (Bengaluru & PLACEZA guidance)."""

from typing import Any

from app.agents.gemini_client import generate_with_gemini

PLACEZA_SYSTEM_PROMPT = (
    "You are the PLACEZA Real Estate Assistant for Bengaluru, India. "
    "Explain PLACEZA's workflow clearly: customers submit natural-language requirements, "
    "the system finds exact matches before close matches, and property details such as full address "
    "and owner contact info remain strictly protected until the seller/landlord approves disclosure. "
    "Never claim AI checks or seller approvals prove legal ownership."
)


def answer_assistant_question(question: str, user_role: str) -> dict[str, Any]:
    """Answer general Bengaluru real estate or PLACEZA platform questions."""
    gem = generate_with_gemini(
        f"User role: {user_role}\nQuestion: {question}",
        system_instruction=PLACEZA_SYSTEM_PROMPT,
    )
    if gem.ok and gem.text:
        answer = gem.text
    else:
        q = question.lower()
        if any(w in q for w in ("approval", "disclosure", "contact", "address", "privacy")):
            answer = (
                "In PLACEZA, exact street addresses and private owner/customer contact details are locked "
                "by default. Matching opportunities are sent to the authorized seller, landlord, or broker, "
                "and restricted fields are disclosed by the backend only after explicit seller acceptance."
            )
        elif any(w in q for w in ("exact", "close", "match", "criteria")):
            answer = (
                "PLACEZA separates matches into Exact and Close. Mandatory rules like transaction type "
                "(rent vs sale) and property category (residential vs commercial) are never relaxed. "
                "Exact matches always appear before close matches (such as adjacent Bengaluru localities "
                "like Whitefield/Brookefield or budgets within ±20% when not locked as mandatory)."
            )
        else:
            answer = (
                "PLACEZA helps buyers, sellers, tenants, landlords, and brokers discover residential and "
                "commercial properties across Bengaluru. Submit a requirement in plain English, review "
                "exact and close matches, and wait for seller approval before restricted details are unlocked."
            )

    return {
        "answer": answer,
        "provider": gem.provider,
        "model_name": gem.model_name,
        "latency_ms": gem.latency_ms,
        "error_message": gem.error_message,
        "disclaimer": "Informational guidance only; verify legal documents independently before transactions.",
    }

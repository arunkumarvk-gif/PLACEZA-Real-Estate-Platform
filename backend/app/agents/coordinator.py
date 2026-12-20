"""Central AI Coordinator routing tasks across PLACEZA's six specialized agents."""

from typing import Any

from sqlalchemy.orm import Session

from app.agents import (
    assistant_agent,
    customer_management_agent,
    document_processing_agent,
    listing_verification_agent,
    price_analysis_agent,
    requirement_matching_agent,
)
from app.db.models import Document, Property, PropertyMatch, Requirement, User
from app.services.audit import record_ai_activity
from app.services.matching_engine import run_matching_for_requirement


class CentralAICoordinator:
    """Single modular entry point routing AI tasks and recording telemetry."""

    def dispatch(
        self,
        db: Session,
        *,
        user: User,
        task_type: str,
        message: str | None = None,
        property_id: int | None = None,
        document_id: int | None = None,
        explicit_mandatory: list[str] | None = None,
        preferred_localities: list[str] | None = None,
        commit_activity: bool = True,
        activity_input_summary: str | None = None,
        activity_output_summary: str | None = None,
    ) -> dict[str, Any]:
        agent_name: str
        result: dict[str, Any]
        disclaimer: str | None = None

        if task_type == "match_requirements":
            agent_name = "Property Requirement Matching Agent"
            if not message:
                raise ValueError("A natural-language requirement message is required.")
            analysis_options: dict[str, Any] = {
                "explicit_mandatory": explicit_mandatory,
            }
            if preferred_localities is not None:
                analysis_options["preferred_localities"] = preferred_localities
            result = requirement_matching_agent.analyze_requirement(
                message,
                **analysis_options,
            )
        elif task_type == "verify_listing":
            agent_name = "Listing Verification Agent"
            if not property_id:
                raise ValueError("property_id is required for listing verification.")
            prop = db.get(Property, property_id)
            if prop is None:
                raise LookupError(f"Property #{property_id} not found.")
            result = listing_verification_agent.verify_listing(db, prop)
            disclaimer = result.get("disclaimer")
        elif task_type == "analyze_price":
            agent_name = "Price Analysis Agent"
            if not property_id:
                raise ValueError("property_id is required for price analysis.")
            prop = db.get(Property, property_id)
            if prop is None:
                raise LookupError(f"Property #{property_id} not found.")
            result = price_analysis_agent.analyze_property_price(db, prop)
            disclaimer = result.get("disclaimer")
        elif task_type == "summarize_document":
            agent_name = "Document Processing Agent"
            if not document_id:
                raise ValueError("document_id is required for document summarization.")
            doc = db.get(Document, document_id)
            if doc is None:
                raise LookupError(f"Document #{document_id} not found.")
            if user.role != "admin" and doc.owner_id != user.id:
                raise PermissionError("You are not authorized to access this document.")
            result = document_processing_agent.summarize_document(
                doc.extracted_text, doc.original_filename, []
            )
            disclaimer = result.get("disclaimer")
        elif task_type == "summarize_enquiries":
            agent_name = "Customer Management Agent"
            result = customer_management_agent.summarize_user_enquiries(db, user)
        elif task_type == "assistant_chat":
            agent_name = "Real Estate Assistant Agent"
            if not message:
                raise ValueError("A question message is required for the assistant.")
            result = assistant_agent.answer_assistant_question(message, user.role)
            disclaimer = result.get("disclaimer")
        else:
            raise ValueError(f"Unsupported AI task_type '{task_type}'.")

        provider = str(result.get("provider", "deterministic_fallback"))
        status = "success" if provider == "gemini" else "fallback"
        error_message = result.get("error_message")

        record_ai_activity(
            db,
            user_id=user.id,
            agent_name=agent_name,
            task_type=task_type,
            provider=provider,
            model_name=result.get("model_name"),
            status=status,
            input_summary=(
                activity_input_summary
                if activity_input_summary is not None
                else message or f"property_id={property_id}, document_id={document_id}"
            ),
            output_summary=(
                activity_output_summary
                if activity_output_summary is not None
                else str(result)[:450]
            ),
            error_message=error_message,
            latency_ms=result.get("latency_ms"),
        )
        if commit_activity:
            db.commit()
        else:
            db.flush()

        return {
            "agent_name": agent_name,
            "task_type": task_type,
            "provider": provider,
            "model_name": result.get("model_name"),
            "status": status,
            "result": result,
            "disclaimer": disclaimer,
            "error_message": error_message,
        }

    def match_requirement(
        self,
        db: Session,
        requirement: Requirement,
    ) -> list[PropertyMatch]:
        """Run persisted requirement criteria through the existing matching engine."""
        return run_matching_for_requirement(db, requirement)


coordinator = CentralAICoordinator()

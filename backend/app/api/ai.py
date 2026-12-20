"""Central AI Coordinator API routes and agent telemetry endpoints."""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.agents.coordinator import coordinator
from app.core.config import settings
from app.db.database import get_db
from app.db.models import AIActivityLog, User
from app.schemas.operations import (
    AIActivityLogOut,
    AICoordinatorRequest,
    AICoordinatorResponse,
)
from app.services.auth_deps import get_current_user

router = APIRouter(prefix="/ai", tags=["ai"])


@router.get("/status")
def ai_status() -> dict[str, object]:
    """Report Gemini integration status and registered agents honestly."""
    return {
        "gemini_configured": settings.is_gemini_configured,
        "gemini_model": settings.gemini_model if settings.is_gemini_configured else None,
        "fallback_mode": not settings.is_gemini_configured,
        "agents": [
            "Property Requirement Matching Agent",
            "Listing Verification Agent",
            "Price Analysis Agent",
            "Document Processing Agent",
            "Customer Management Agent",
            "Real Estate Assistant Agent",
        ],
    }


@router.post("/coordinate", response_model=AICoordinatorResponse)
def coordinate_ai_task(
    payload: AICoordinatorRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> AICoordinatorResponse:
    """Route an AI task through the Central AI Coordinator to one of the six agents."""
    try:
        res = coordinator.dispatch(
            db,
            user=current_user,
            task_type=payload.task_type,
            message=payload.message,
            property_id=payload.property_id,
            document_id=payload.document_id,
        )
        return AICoordinatorResponse(**res)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    except LookupError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except PermissionError as exc:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)) from exc


@router.get("/logs", response_model=list[AIActivityLogOut])
def my_ai_logs(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[AIActivityLogOut]:
    stmt = select(AIActivityLog).order_by(AIActivityLog.created_at.desc()).limit(50)
    if current_user.role != "admin":
        stmt = stmt.where(AIActivityLog.user_id == current_user.id)
    rows = db.scalars(stmt).all()
    return [
        AIActivityLogOut(
            id=r.id,
            user_id=r.user_id,
            agent_name=r.agent_name,
            task_type=r.task_type,
            provider=r.provider,
            model_name=r.model_name,
            status=r.status,
            input_summary=r.input_summary,
            output_summary=r.output_summary,
            error_message=r.error_message,
            latency_ms=r.latency_ms,
            created_at=r.created_at,
        )
        for r in rows
    ]

"""Audit logging and AI activity telemetry helpers."""

import json
from typing import Any

from sqlalchemy.orm import Session

from app.db.models import AIActivityLog, AuditLog


def record_audit_log(
    db: Session,
    *,
    action: str,
    resource_type: str,
    resource_id: str | int | None = None,
    actor_user_id: int | None = None,
    actor_role: str | None = None,
    details: dict[str, Any] | None = None,
    status: str = "success",
) -> AuditLog:
    """Persist an auditable security or workflow event."""
    entry = AuditLog(
        actor_user_id=actor_user_id,
        actor_role=actor_role,
        action=action,
        resource_type=resource_type,
        resource_id=str(resource_id) if resource_id is not None else None,
        details_json=json.dumps(details or {}),
        status=status,
    )
    db.add(entry)
    return entry


def record_ai_activity(
    db: Session,
    *,
    user_id: int | None,
    agent_name: str,
    task_type: str,
    provider: str,
    model_name: str | None,
    status: str,
    input_summary: str,
    output_summary: str,
    error_message: str | None = None,
    latency_ms: int | None = None,
) -> AIActivityLog:
    """Persist AI coordinator/agent execution telemetry."""
    entry = AIActivityLog(
        user_id=user_id,
        agent_name=agent_name,
        task_type=task_type,
        provider=provider,
        model_name=model_name,
        status=status,
        input_summary=input_summary[:500],
        output_summary=output_summary[:500],
        error_message=error_message[:500] if error_message else None,
        latency_ms=latency_ms,
    )
    db.add(entry)
    return entry

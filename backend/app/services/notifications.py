"""Transactional notification creation and safe related-target resolution."""

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db.models import (
    Notification,
    Property,
    PropertyMatch,
    Requirement,
    RequirementRevision,
    User,
)
from app.schemas.notifications import NotificationOut
from app.services.auth_deps import can_manage_property


def create_notification(
    db: Session,
    *,
    recipient_id: int,
    event_key: str,
    notification_type: str,
    title: str,
    message: str,
    related_entity_type: str | None = None,
    related_entity_id: int | None = None,
) -> bool:
    """Insert once per recipient and event, leaving the caller's transaction intact."""
    notification = Notification(
        recipient_id=recipient_id,
        event_key=event_key,
        notification_type=notification_type,
        title=title,
        message=message,
        related_entity_type=related_entity_type,
        related_entity_id=related_entity_id,
    )
    try:
        with db.begin_nested():
            db.add(notification)
            db.flush()
    except IntegrityError:
        existing_id = db.scalar(
            select(Notification.id).where(
                Notification.recipient_id == recipient_id,
                Notification.event_key == event_key,
            )
        )
        if existing_id is not None:
            return False
        raise
    return True


def _target_url(
    db: Session,
    notification: Notification,
    user: User,
) -> str | None:
    if notification.related_entity_type == "requirement":
        requirement = db.get(Requirement, notification.related_entity_id)
        if requirement is None:
            return None
        if user.role in {"buyer", "tenant", "admin"} and (
            user.role == "admin" or requirement.customer_id == user.id
        ):
            return f"/matches?requirementId={requirement.id}"
        return None

    if notification.related_entity_type != "property_match":
        return None

    match = db.get(PropertyMatch, notification.related_entity_id)
    if match is None:
        return None
    revision = db.get(RequirementRevision, match.revision_id)
    requirement = db.get(Requirement, match.requirement_id)
    if (
        revision is None
        or requirement is None
        or revision.requirement_id != requirement.id
        or revision.revision_number != requirement.current_revision_number
        or match.status != "pending_seller"
    ):
        return None

    prop = db.get(Property, match.property_id)
    if prop is None or not can_manage_property(user, prop):
        return None
    return f"/seller/matches/{match.id}"


def serialize_notification(
    db: Session,
    notification: Notification,
    user: User,
) -> NotificationOut:
    """Return a notification without exposing inaccessible or superseded targets."""
    return NotificationOut(
        id=notification.id,
        notification_type=notification.notification_type,
        title=notification.title,
        message=notification.message,
        related_entity_type=notification.related_entity_type,
        related_entity_id=notification.related_entity_id,
        created_at=notification.created_at,
        read_at=notification.read_at,
        target_url=_target_url(db, notification, user),
    )
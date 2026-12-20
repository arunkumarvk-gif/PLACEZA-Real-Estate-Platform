"""Response schemas for recipient-owned notifications."""

from datetime import datetime

from pydantic import BaseModel


class NotificationOut(BaseModel):
    id: int
    notification_type: str
    title: str
    message: str
    related_entity_type: str | None = None
    related_entity_id: int | None = None
    created_at: datetime
    read_at: datetime | None = None
    target_url: str | None = None


class NotificationUnreadCountOut(BaseModel):
    unread_count: int
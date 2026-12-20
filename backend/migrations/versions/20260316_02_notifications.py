"""Add persistent recipient-scoped notifications."""

from alembic import op
import sqlalchemy as sa

revision = "20260316_02"
down_revision = "20260316_01"
branch_labels = None
depends_on = None


def upgrade() -> None:
    if op.get_bind().dialect.name != "sqlite":
        # The PostgreSQL baseline already contains the notifications table.
        return
    op.create_table(
        "notifications",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "recipient_id",
            sa.Integer(),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("notification_type", sa.String(length=80), nullable=False),
        sa.Column("title", sa.String(length=160), nullable=False),
        sa.Column("message", sa.Text(), nullable=False),
        sa.Column("related_entity_type", sa.String(length=40), nullable=True),
        sa.Column("related_entity_id", sa.Integer(), nullable=True),
        sa.Column("event_key", sa.String(length=200), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("read_at", sa.DateTime(timezone=True), nullable=True),
        sa.UniqueConstraint(
            "recipient_id",
            "event_key",
            name="uq_notification_recipient_event",
        ),
    )
    op.create_index(
        "ix_notifications_id",
        "notifications",
        ["id"],
    )
    op.create_index(
        "ix_notifications_recipient_read_created",
        "notifications",
        ["recipient_id", "read_at", "created_at"],
    )
    op.create_index(
        "ix_notifications_recipient_id",
        "notifications",
        ["recipient_id"],
    )


def downgrade() -> None:
    raise RuntimeError(
        "Notifications are persistent history; restore a pre-migration backup instead "
        "of dropping notification records."
    )

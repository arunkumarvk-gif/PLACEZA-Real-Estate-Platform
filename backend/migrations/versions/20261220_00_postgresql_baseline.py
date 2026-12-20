"""Create the complete current PLACEZA schema on a fresh PostgreSQL database.

The existing SQLite migration chain upgrades databases created by the earlier
academic prototype. A new PostgreSQL deployment instead starts from the
current SQLAlchemy metadata, then marks the legacy SQLite-only steps as
compatible no-ops. Future schema changes must use new forward migrations.
"""

from alembic import op

revision = "20261220_00"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    connection = op.get_bind()
    if connection.dialect.name == "postgresql":
        # env.py imports all ORM models before running migrations.
        from app.db.database import Base

        Base.metadata.create_all(bind=connection)


def downgrade() -> None:
    raise RuntimeError(
        "PLACEZA production schema is not safely reversible; restore a database backup."
    )

"""Add structured preferred localities to requirement criteria."""

import json

from alembic import op
import sqlalchemy as sa

revision = "20260316_03"
down_revision = "20260316_02"
branch_labels = None
depends_on = None


def upgrade() -> None:
    connection = op.get_bind()
    if connection.dialect.name != "sqlite":
        raise RuntimeError("The preferred-localities migration currently supports SQLite only.")

    tables = set(sa.inspect(connection).get_table_names())
    if "requirement_criteria" not in tables:
        raise RuntimeError(
            "requirement_criteria is missing; upgrade the existing schema before this migration."
        )

    columns = {
        row[1]
        for row in connection.exec_driver_sql("PRAGMA table_info('requirement_criteria')")
    }
    if "preferred_localities_json" not in columns:
        op.add_column(
            "requirement_criteria",
            sa.Column(
                "preferred_localities_json",
                sa.Text(),
                nullable=False,
                server_default=sa.text("'[]'"),
            ),
        )

    rows = connection.exec_driver_sql(
        "SELECT id, locality, preferred_localities_json "
        "FROM requirement_criteria ORDER BY id"
    ).mappings().all()
    for row in rows:
        locality = row["locality"]
        if not locality:
            continue
        try:
            preferred_localities = json.loads(row["preferred_localities_json"] or "[]")
        except (json.JSONDecodeError, TypeError):
            preferred_localities = []
        if not isinstance(preferred_localities, list) or not preferred_localities:
            connection.execute(
                sa.text(
                    "UPDATE requirement_criteria "
                    "SET preferred_localities_json = :value WHERE id = :id"
                ),
                {
                    "value": json.dumps([locality], separators=(",", ":")),
                    "id": row["id"],
                },
            )


def downgrade() -> None:
    raise RuntimeError(
        "Preferred-locality lists may contain multiple values; restore a pre-migration "
        "backup rather than dropping the structured locality data."
    )

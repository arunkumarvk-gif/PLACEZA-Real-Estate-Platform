"""Version requirements and isolate matches by revision."""

import json

from alembic import op
import sqlalchemy as sa

revision = "20260316_01"
down_revision = "20261220_00"
branch_labels = None
depends_on = None

_CRITERIA_COLUMNS = (
    "property_category",
    "property_type",
    "transaction_type",
    "locality",
    "city",
    "min_budget",
    "max_budget",
    "bedrooms",
    "min_area_sqft",
    "furnishing",
    "preferences_json",
    "mandatory_fields_json",
    "missing_fields_json",
)


def _table_exists(connection, name: str) -> bool:
    return connection.exec_driver_sql(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?",
        (name,),
    ).first() is not None


def upgrade() -> None:
    connection = op.get_bind()
    if connection.dialect.name != "sqlite":
        # Fresh PostgreSQL databases already receive the current schema from the baseline.
        return
    if _table_exists(connection, "requirement_revisions"):
        raise RuntimeError(
            "requirement_revisions already exists without this Alembic revision; "
            "inspect the database before proceeding."
        )

    requirements_columns = {
        row[1]
        for row in connection.exec_driver_sql("PRAGMA table_info('requirements')")
    }
    matches_columns = {
        row[1]
        for row in connection.exec_driver_sql("PRAGMA table_info('property_matches')")
    }
    if "current_revision_number" in requirements_columns or "revision_id" in matches_columns:
        raise RuntimeError(
            "The database has a partial requirement-revision schema; refusing an unsafe upgrade."
        )

    connection.exec_driver_sql(
        "ALTER TABLE requirements "
        "ADD COLUMN current_revision_number INTEGER NOT NULL DEFAULT 1"
    )
    op.create_table(
        "requirement_revisions",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "requirement_id",
            sa.Integer(),
            sa.ForeignKey("requirements.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("revision_number", sa.Integer(), nullable=False),
        sa.Column("raw_text", sa.Text(), nullable=False),
        sa.Column("criteria_snapshot_json", sa.Text(), nullable=False),
        sa.Column("ai_summary", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint(
            "requirement_id",
            "revision_number",
            name="uq_requirement_revision_number",
        ),
    )
    op.create_index(
        "ix_requirement_revisions_id",
        "requirement_revisions",
        ["id"],
    )
    op.create_index(
        "ix_requirement_revisions_requirement_id",
        "requirement_revisions",
        ["requirement_id"],
    )

    requirements = connection.exec_driver_sql(
        "SELECT id, raw_text, ai_summary, created_at, updated_at "
        "FROM requirements ORDER BY id"
    ).mappings().all()
    criteria_rows = connection.exec_driver_sql(
        "SELECT requirement_id, "
        + ", ".join(_CRITERIA_COLUMNS)
        + " FROM requirement_criteria"
    ).mappings().all()
    criteria_by_requirement = {
        row["requirement_id"]: {
            column: row[column] for column in _CRITERIA_COLUMNS
        }
        for row in criteria_rows
    }

    revision_by_requirement: dict[int, int] = {}
    for revision_id, requirement in enumerate(requirements, start=1):
        requirement_id = requirement["id"]
        connection.exec_driver_sql(
            "INSERT INTO requirement_revisions "
            "(id, requirement_id, revision_number, raw_text, criteria_snapshot_json, "
            "ai_summary, created_at, updated_at) VALUES (?, ?, 1, ?, ?, ?, ?, ?)",
            (
                revision_id,
                requirement_id,
                requirement["raw_text"],
                json.dumps(
                    criteria_by_requirement.get(requirement_id, {}),
                    sort_keys=True,
                    separators=(",", ":"),
                ),
                requirement["ai_summary"],
                requirement["created_at"],
                requirement["updated_at"],
            ),
        )
        revision_by_requirement[requirement_id] = revision_id

    connection.exec_driver_sql(
        """
        CREATE TABLE property_matches_new (
            id INTEGER NOT NULL,
            requirement_id INTEGER NOT NULL,
            revision_id INTEGER NOT NULL,
            property_id INTEGER NOT NULL,
            match_type VARCHAR(20) NOT NULL,
            score FLOAT NOT NULL,
            explanation TEXT NOT NULL,
            matched_criteria_json TEXT NOT NULL,
            mismatched_criteria_json TEXT NOT NULL,
            status VARCHAR(40) NOT NULL,
            created_at DATETIME NOT NULL,
            updated_at DATETIME NOT NULL,
            PRIMARY KEY (id),
            CONSTRAINT uq_match_revision_prop UNIQUE (revision_id, property_id),
            FOREIGN KEY(requirement_id) REFERENCES requirements (id) ON DELETE CASCADE,
            FOREIGN KEY(revision_id) REFERENCES requirement_revisions (id) ON DELETE CASCADE,
            FOREIGN KEY(property_id) REFERENCES properties (id) ON DELETE CASCADE
        )
        """
    )
    old_matches = connection.exec_driver_sql(
        "SELECT id, requirement_id, property_id, match_type, score, explanation, "
        "matched_criteria_json, mismatched_criteria_json, status, created_at, updated_at "
        "FROM property_matches ORDER BY id"
    ).mappings().all()
    for match in old_matches:
        revision_id = revision_by_requirement.get(match["requirement_id"])
        if revision_id is None:
            raise RuntimeError(
                f"Match {match['id']} refers to a requirement without a revision."
            )
        connection.exec_driver_sql(
            "INSERT INTO property_matches_new "
            "(id, requirement_id, revision_id, property_id, match_type, score, explanation, "
            "matched_criteria_json, mismatched_criteria_json, status, created_at, updated_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                match["id"],
                match["requirement_id"],
                revision_id,
                match["property_id"],
                match["match_type"],
                match["score"],
                match["explanation"],
                match["matched_criteria_json"],
                match["mismatched_criteria_json"],
                match["status"],
                match["created_at"],
                match["updated_at"],
            ),
        )

    connection.exec_driver_sql("DROP TABLE property_matches")
    connection.exec_driver_sql(
        "ALTER TABLE property_matches_new RENAME TO property_matches"
    )
    for name, columns in (
        ("ix_property_matches_id", "id"),
        ("ix_property_matches_requirement_id", "requirement_id"),
        ("ix_property_matches_revision_id", "revision_id"),
        ("ix_property_matches_property_id", "property_id"),
        ("ix_property_matches_status", "status"),
    ):
        connection.exec_driver_sql(
            f'CREATE INDEX "{name}" ON property_matches ("{columns}")'
        )
    connection.exec_driver_sql(
        "CREATE INDEX ix_matches_req_type_score "
        "ON property_matches (requirement_id, match_type, score)"
    )


def downgrade() -> None:
    raise RuntimeError(
        "Requirement revisions are historical records; restore a pre-migration backup "
        "instead of downgrading and losing revision history."
    )

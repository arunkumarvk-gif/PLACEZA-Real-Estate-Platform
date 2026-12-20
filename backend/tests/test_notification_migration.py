import sqlite3
from pathlib import Path

from alembic import command
from alembic.config import Config
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.db.database import Base
from app.db.models import (
    DisclosureRecord,
    Property,
    PropertyMatch,
    Requirement,
    RequirementRevision,
    SellerResponse,
    User,
)


def test_notification_migration_preserves_existing_records_on_temporary_database(
    tmp_path,
):
    database_path = tmp_path / "notification_migration.sqlite"
    database_url = f"sqlite:///{database_path.as_posix()}"
    engine = create_engine(database_url, future=True)
    existing_tables = [
        table for table in Base.metadata.sorted_tables
        if table.name != "notifications"
    ]
    Base.metadata.create_all(engine, tables=existing_tables)

    with Session(engine) as db:
        buyer = User(
            full_name="Migration Test Buyer",
            email="migration-buyer@example.invalid",
            password_hash="not-a-real-password",
            role="buyer",
        )
        landlord = User(
            full_name="Migration Test Landlord",
            email="migration-landlord@example.invalid",
            password_hash="not-a-real-password",
            role="landlord",
        )
        db.add_all([buyer, landlord])
        db.flush()
        prop = Property(
            owner_id=landlord.id,
            title="Fictional migration fixture",
            description="Temporary migration-test listing.",
            property_category="residential",
            property_type="residential_apartment",
            transaction_type="rent",
            locality="Whitefield",
            full_address="Temporary fixture address",
            price=25000,
            area_sqft=1000,
        )
        requirement = Requirement(
            customer_id=buyer.id,
            raw_text="Temporary migration-test requirement.",
            status="matched",
            current_revision_number=1,
        )
        db.add_all([prop, requirement])
        db.flush()
        revision = RequirementRevision(
            requirement_id=requirement.id,
            revision_number=1,
            raw_text=requirement.raw_text,
            criteria_snapshot_json='{"locality":"Whitefield"}',
        )
        db.add(revision)
        db.flush()
        match = PropertyMatch(
            requirement_id=requirement.id,
            revision_id=revision.id,
            property_id=prop.id,
            match_type="exact",
            score=100,
            explanation="Temporary historical match.",
            matched_criteria_json="[]",
            mismatched_criteria_json="[]",
            status="accepted",
        )
        db.add(match)
        db.flush()
        db.add_all(
            [
                SellerResponse(
                    match_id=match.id,
                    responder_id=landlord.id,
                    decision="accepted",
                    approved_fields_json='["full_address"]',
                ),
                DisclosureRecord(
                    match_id=match.id,
                    property_id=prop.id,
                    customer_id=buyer.id,
                    approved_by_user_id=landlord.id,
                    is_disclosed=True,
                    approved_fields_json='["full_address"]',
                ),
            ]
        )
        db.commit()
        expected = {
            "buyer_id": buyer.id,
            "property_id": prop.id,
            "requirement_id": requirement.id,
            "revision_id": revision.id,
            "match_id": match.id,
        }

    with sqlite3.connect(database_path) as connection:
        connection.execute(
            "CREATE TABLE alembic_version "
            "(version_num VARCHAR(32) NOT NULL PRIMARY KEY)"
        )
        connection.execute(
            "INSERT INTO alembic_version(version_num) VALUES (?)",
            ("20260316_01",),
        )
        connection.commit()

    config_path = Path(__file__).resolve().parents[1] / "alembic.ini"
    config = Config(str(config_path))
    config.attributes["database_url"] = database_url
    command.upgrade(config, "head")
    command.upgrade(config, "head")

    with sqlite3.connect(database_path) as connection:
        connection.row_factory = sqlite3.Row
        for table, record_id in (
            ("users", expected["buyer_id"]),
            ("properties", expected["property_id"]),
            ("requirements", expected["requirement_id"]),
            ("requirement_revisions", expected["revision_id"]),
        ):
            assert connection.execute(
                f"SELECT id FROM {table} WHERE id=?",
                (record_id,),
            ).fetchone()["id"] == record_id
        assert connection.execute(
            "SELECT id, revision_id, status FROM property_matches WHERE id=?",
            (expected["match_id"],),
        ).fetchone()[:] == (
            expected["match_id"],
            expected["revision_id"],
            "accepted",
        )
        assert connection.execute(
            "SELECT decision FROM seller_responses WHERE match_id=?",
            (expected["match_id"],),
        ).fetchone()["decision"] == "accepted"
        assert connection.execute(
            "SELECT is_disclosed FROM disclosure_records WHERE match_id=?",
            (expected["match_id"],),
        ).fetchone()["is_disclosed"] == 1
        assert connection.execute(
            "SELECT COUNT(*) FROM notifications"
        ).fetchone()[0] == 0
        notification_values = (
            expected["buyer_id"],
            "migration-idempotency-key",
            "matching_opportunity",
            "New opportunity",
            "A property matches the current requirement.",
            "2025-01-01 00:00:00",
        )
        insert_notification = (
            "INSERT INTO notifications "
            "(recipient_id, event_key, notification_type, title, message, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?)"
        )
        connection.execute(insert_notification, notification_values)
        with pytest.raises(sqlite3.IntegrityError):
            connection.execute(insert_notification, notification_values)
        assert connection.execute(
            "SELECT version_num FROM alembic_version"
        ).fetchone()[0] == "20260316_03"
        assert connection.execute("PRAGMA foreign_key_check").fetchall() == []

    engine.dispose()

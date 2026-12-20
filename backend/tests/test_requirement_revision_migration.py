import json
import sqlite3
from pathlib import Path

from alembic import command
from alembic.config import Config


_CREATED_AT = "2025-01-01 00:00:00"


def _create_legacy_database(path: Path) -> None:
    connection = sqlite3.connect(path)
    connection.execute("PRAGMA foreign_keys=ON")
    connection.executescript(
        """
        CREATE TABLE users (id INTEGER PRIMARY KEY);
        CREATE TABLE requirements (
            id INTEGER PRIMARY KEY,
            customer_id INTEGER NOT NULL REFERENCES users(id),
            raw_text TEXT NOT NULL,
            status VARCHAR(40) NOT NULL,
            clarification_questions_json TEXT NOT NULL,
            ai_summary TEXT,
            created_at DATETIME NOT NULL,
            updated_at DATETIME NOT NULL
        );
        CREATE TABLE properties (id INTEGER PRIMARY KEY);
        CREATE TABLE requirement_criteria (
            id INTEGER PRIMARY KEY,
            requirement_id INTEGER NOT NULL UNIQUE REFERENCES requirements(id) ON DELETE CASCADE,
            property_category VARCHAR(30),
            property_type VARCHAR(50),
            transaction_type VARCHAR(20),
            locality VARCHAR(100),
            city VARCHAR(80) NOT NULL,
            min_budget INTEGER,
            max_budget INTEGER,
            bedrooms INTEGER,
            min_area_sqft INTEGER,
            furnishing VARCHAR(30),
            preferences_json TEXT NOT NULL,
            mandatory_fields_json TEXT NOT NULL,
            missing_fields_json TEXT NOT NULL,
            created_at DATETIME NOT NULL,
            updated_at DATETIME NOT NULL
        );
        CREATE TABLE property_matches (
            id INTEGER PRIMARY KEY,
            requirement_id INTEGER NOT NULL REFERENCES requirements(id) ON DELETE CASCADE,
            property_id INTEGER NOT NULL REFERENCES properties(id) ON DELETE CASCADE,
            match_type VARCHAR(20) NOT NULL,
            score FLOAT NOT NULL,
            explanation TEXT NOT NULL,
            matched_criteria_json TEXT NOT NULL,
            mismatched_criteria_json TEXT NOT NULL,
            status VARCHAR(40) NOT NULL,
            created_at DATETIME NOT NULL,
            updated_at DATETIME NOT NULL,
            CONSTRAINT uq_match_req_prop UNIQUE (requirement_id, property_id)
        );
        CREATE TABLE seller_responses (
            id INTEGER PRIMARY KEY,
            match_id INTEGER NOT NULL REFERENCES property_matches(id) ON DELETE CASCADE,
            responder_id INTEGER NOT NULL REFERENCES users(id),
            decision VARCHAR(40) NOT NULL,
            notes TEXT,
            clarification_prompt TEXT,
            approved_fields_json TEXT NOT NULL,
            responded_at DATETIME NOT NULL,
            created_at DATETIME NOT NULL,
            updated_at DATETIME NOT NULL
        );
        CREATE TABLE disclosure_records (
            id INTEGER PRIMARY KEY,
            match_id INTEGER NOT NULL UNIQUE REFERENCES property_matches(id) ON DELETE CASCADE,
            property_id INTEGER NOT NULL REFERENCES properties(id),
            customer_id INTEGER NOT NULL REFERENCES users(id),
            approved_by_user_id INTEGER REFERENCES users(id),
            is_disclosed BOOLEAN NOT NULL,
            approved_fields_json TEXT NOT NULL,
            disclaimer TEXT NOT NULL,
            approved_at DATETIME,
            revoked_at DATETIME,
            created_at DATETIME NOT NULL,
            updated_at DATETIME NOT NULL
        );
        CREATE TABLE enquiries (
            id INTEGER PRIMARY KEY,
            property_id INTEGER NOT NULL REFERENCES properties(id),
            match_id INTEGER REFERENCES property_matches(id),
            customer_id INTEGER NOT NULL REFERENCES users(id),
            assigned_to_user_id INTEGER REFERENCES users(id),
            subject TEXT NOT NULL,
            message TEXT NOT NULL,
            status VARCHAR(40) NOT NULL,
            reply_text TEXT,
            created_at DATETIME NOT NULL,
            updated_at DATETIME NOT NULL
        );
        CREATE TABLE audit_logs (
            id INTEGER PRIMARY KEY,
            actor_user_id INTEGER REFERENCES users(id),
            actor_role VARCHAR(30),
            action VARCHAR(100) NOT NULL,
            resource_type VARCHAR(60) NOT NULL,
            resource_id VARCHAR(60),
            details_json TEXT NOT NULL,
            status VARCHAR(30) NOT NULL,
            created_at DATETIME NOT NULL,
            updated_at DATETIME NOT NULL
        );
        INSERT INTO users (id) VALUES (1);
        INSERT INTO properties (id) VALUES (20);
        INSERT INTO requirements VALUES (
            10, 1, '2 BHK fictional apartment requirement', 'matched', '[]',
            'Summary', '2025-01-01 00:00:00', '2025-01-01 00:00:00'
        );
        INSERT INTO requirement_criteria VALUES (
            11, 10, 'residential', 'residential_apartment', 'rent',
            'Whitefield', 'Bengaluru', 20000, 30000, 2, 800,
            NULL, '[]', '[\"locality\", \"max_budget\", \"bedrooms\"]', '[]',
            '2025-01-01 00:00:00', '2025-01-01 00:00:00'
        );
        INSERT INTO property_matches VALUES (
            30, 10, 20, 'exact', 100.0, 'Legacy match', '[]', '[]', 'accepted',
            '2025-01-01 00:00:00', '2025-01-01 00:00:00'
        );
        INSERT INTO seller_responses VALUES (
            40, 30, 1, 'accepted', 'Approved', NULL, '[\"full_address\"]',
            '2025-01-01 00:00:00', '2025-01-01 00:00:00', '2025-01-01 00:00:00'
        );
        INSERT INTO disclosure_records VALUES (
            50, 30, 20, 1, 1, 1, '[\"full_address\"]', 'Legacy approval',
            '2025-01-01 00:00:00', NULL,
            '2025-01-01 00:00:00', '2025-01-01 00:00:00'
        );
        INSERT INTO enquiries VALUES (
            60, 20, 30, 1, NULL, 'Question', 'Message', 'open', NULL,
            '2025-01-01 00:00:00', '2025-01-01 00:00:00'
        );
        INSERT INTO audit_logs VALUES (
            70, 1, 'admin', 'legacy_action', 'requirement', '10', '{}', 'success',
            '2025-01-01 00:00:00', '2025-01-01 00:00:00'
        );
        """
    )
    connection.commit()
    connection.close()


def test_migration_preserves_legacy_history_and_allows_per_revision_matches(tmp_path):
    database_path = tmp_path / "legacy.sqlite"
    _create_legacy_database(database_path)

    config_path = Path(__file__).resolve().parents[1] / "alembic.ini"
    config = Config(str(config_path))
    config.attributes["database_url"] = f"sqlite:///{database_path.as_posix()}"
    command.upgrade(config, "20260316_02")
    notification_connection = sqlite3.connect(database_path)
    notification_connection.execute(
        "INSERT INTO notifications "
        "(id, recipient_id, notification_type, title, message, related_entity_type, "
        "related_entity_id, event_key, created_at, read_at) "
        "VALUES (80, 1, 'seller_accepted', 'Accepted', 'Synthetic notification', "
        "'requirement', 10, 'synthetic-notice', ?, NULL)",
        (_CREATED_AT,),
    )
    notification_connection.commit()
    notification_connection.close()
    command.upgrade(config, "head")
    command.upgrade(config, "head")

    connection = sqlite3.connect(database_path)
    connection.row_factory = sqlite3.Row
    expected_ids = {
        "requirements": [10],
        "requirement_criteria": [11],
        "property_matches": [30],
        "seller_responses": [40],
        "disclosure_records": [50],
        "enquiries": [60],
        "audit_logs": [70],
        "notifications": [80],
    }
    for table, ids in expected_ids.items():
        actual = [
            row[0]
            for row in connection.execute(f"SELECT id FROM {table} ORDER BY id")
        ]
        assert actual == ids

    match = connection.execute(
        "SELECT id, requirement_id, revision_id, property_id, status "
        "FROM property_matches WHERE id=30"
    ).fetchone()
    revision = connection.execute(
        "SELECT requirement_id, revision_number, raw_text, criteria_snapshot_json "
        "FROM requirement_revisions WHERE id=?",
        (match["revision_id"],),
    ).fetchone()
    assert tuple(match) == (30, 10, match["revision_id"], 20, "accepted")
    assert revision["requirement_id"] == 10
    assert revision["revision_number"] == 1
    assert revision["raw_text"] == "2 BHK fictional apartment requirement"
    snapshot = json.loads(revision["criteria_snapshot_json"])
    assert snapshot["locality"] == "Whitefield"
    assert snapshot["max_budget"] == 30000
    preferred_localities = connection.execute(
        "SELECT preferred_localities_json FROM requirement_criteria WHERE id=11"
    ).fetchone()[0]
    assert json.loads(preferred_localities) == ["Whitefield"]
    assert connection.execute(
        "SELECT current_revision_number FROM requirements WHERE id=10"
    ).fetchone()[0] == 1

    assert connection.execute(
        "SELECT decision, approved_fields_json FROM seller_responses WHERE id=40"
    ).fetchone()[:] == ("accepted", '["full_address"]')
    assert connection.execute(
        "SELECT is_disclosed, approved_fields_json FROM disclosure_records WHERE id=50"
    ).fetchone()[:] == (1, '["full_address"]')
    assert connection.execute(
        "SELECT match_id FROM enquiries WHERE id=60"
    ).fetchone()[0] == 30
    assert connection.execute(
        "SELECT action FROM audit_logs WHERE id=70"
    ).fetchone()[0] == "legacy_action"
    assert connection.execute(
        "SELECT event_key FROM notifications WHERE id=80"
    ).fetchone()[0] == "synthetic-notice"
    assert connection.execute("PRAGMA foreign_key_check").fetchall() == []

    connection.execute(
        "INSERT INTO requirement_revisions "
        "(requirement_id, revision_number, raw_text, criteria_snapshot_json, "
        "ai_summary, created_at, updated_at) VALUES (10, 2, 'revision 2', '{}', NULL, ?, ?)",
        (_CREATED_AT, _CREATED_AT),
    )
    revision_two_id = connection.execute("SELECT last_insert_rowid()").fetchone()[0]
    connection.execute(
        "UPDATE requirements SET current_revision_number=2 WHERE id=10"
    )
    connection.execute(
        "INSERT INTO property_matches "
        "(id, requirement_id, revision_id, property_id, match_type, score, explanation, "
        "matched_criteria_json, mismatched_criteria_json, status, created_at, updated_at) "
        "VALUES (31, 10, ?, 20, 'exact', 100.0, 'Revised match', '[]', '[]', "
        "'pending_seller', ?, ?)",
        (revision_two_id, _CREATED_AT, _CREATED_AT),
    )
    connection.commit()
    assert connection.execute(
        "SELECT COUNT(*) FROM property_matches WHERE requirement_id=10 AND property_id=20"
    ).fetchone()[0] == 2
    assert connection.execute("PRAGMA foreign_key_check").fetchall() == []
    connection.close()

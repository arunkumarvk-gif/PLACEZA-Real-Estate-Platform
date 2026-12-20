from sqlalchemy import func, select

from app.agents import requirement_matching_agent
from app.db.init_db import DEMO_PASSWORD
from app.db.models import Notification, Requirement, User
from app.services.matching_engine import run_matching_for_requirement
from app.services.notifications import create_notification


def _login(client, email: str) -> dict[str, str]:
    response = client.post(
        "/api/auth/login",
        json={"email": email, "password": DEMO_PASSWORD},
    )
    assert response.status_code == 200, response.text
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def _analysis(_raw_text, explicit_mandatory=None):
    return {
        "criteria": {
            "property_category": "residential",
            "property_type": "residential_apartment",
            "transaction_type": "rent",
            "locality": "Whitefield",
            "city": "Bengaluru",
            "min_budget": 20000,
            "max_budget": 30000,
            "bedrooms": 2,
            "min_area_sqft": 800,
            "furnishing": None,
            "preferences": [],
            "mandatory_fields": explicit_mandatory or [
                "locality",
                "max_budget",
                "bedrooms",
            ],
            "missing_fields": [],
            "clarification_questions": [],
        },
        "ai_summary": "A suitable fictional Bengaluru apartment.",
        "provider": "deterministic_fallback",
        "model_name": None,
        "error_message": None,
        "latency_ms": 0,
    }


def _submit_requirement(client, buyer_headers):
    response = client.post(
        "/api/requirements",
        headers=buyer_headers,
        json={
            "raw_text": (
                "I need a 2 BHK apartment for rent in Whitefield "
                "under 30000 rupees per month."
            ),
            "mandatory_fields": ["locality", "max_budget", "bedrooms"],
        },
    )
    assert response.status_code == 201, response.text
    return response.json()


def test_new_match_notifications_are_recipient_scoped_and_idempotent(
    test_client, monkeypatch
):
    monkeypatch.setattr(
        requirement_matching_agent,
        "analyze_requirement",
        _analysis,
    )
    client, session_factory = test_client
    buyer_headers = _login(client, "buyer@placeza.demo")
    landlord_headers = _login(client, "landlord@placeza.demo")
    broker_headers = _login(client, "broker@placeza.demo")
    admin_headers = _login(client, "admin@placeza.demo")

    submitted = _submit_requirement(client, buyer_headers)
    match = submitted["matches"][0]
    assert match["match_type"] == "exact"

    landlord_notifications = client.get(
        "/api/notifications",
        headers=landlord_headers,
    )
    broker_notifications = client.get(
        "/api/notifications",
        headers=broker_headers,
    )
    assert landlord_notifications.status_code == 200
    assert broker_notifications.status_code == 200
    landlord_match_notice = next(
        notice
        for notice in landlord_notifications.json()
        if notice["related_entity_id"] == match["id"]
    )
    broker_match_notice = next(
        notice
        for notice in broker_notifications.json()
        if notice["related_entity_id"] == match["id"]
    )
    assert landlord_match_notice["notification_type"] == "matching_opportunity"
    assert broker_match_notice["notification_type"] == "matching_opportunity"
    assert landlord_match_notice["target_url"] == f"/seller/matches/{match['id']}"
    landlord_notification_count = len(landlord_notifications.json())
    assert "customer_id" not in landlord_match_notice
    assert "event_key" not in landlord_match_notice

    buyer_notifications = client.get("/api/notifications", headers=buyer_headers)
    admin_notifications = client.get("/api/notifications", headers=admin_headers)
    assert buyer_notifications.status_code == 200
    assert buyer_notifications.json() == []
    assert admin_notifications.status_code == 200
    assert admin_notifications.json() == []
    assert client.get("/api/notifications").status_code == 401

    with session_factory() as db:
        requirement = db.get(Requirement, submitted["id"])
        assert requirement is not None
        landlord = db.scalar(
            select(User).where(User.email == "landlord@placeza.demo")
        )
        assert landlord is not None
        existing_notification = db.scalar(
            select(Notification).where(
                Notification.recipient_id == landlord.id,
                Notification.related_entity_id == match["id"],
            )
        )
        assert existing_notification is not None
        initial_total = db.scalar(select(func.count(Notification.id)))
        duplicate_created = create_notification(
            db,
            recipient_id=landlord.id,
            event_key=existing_notification.event_key,
            notification_type="matching_opportunity",
            title="Duplicate event",
            message="This event must not create another row.",
            related_entity_type="property_match",
            related_entity_id=match["id"],
        )
        assert duplicate_created is False
        run_matching_for_requirement(db, requirement)
        db.commit()
        total = db.scalar(select(func.count(Notification.id)))
        assert total == initial_total

    assert client.get("/api/notifications", headers=landlord_headers).status_code == 200
    assert client.patch(
        f"/api/notifications/{landlord_match_notice['id']}/read",
        headers=admin_headers,
    ).status_code == 404

    marked_read = client.patch(
        f"/api/notifications/{landlord_match_notice['id']}/read",
        headers=landlord_headers,
    )
    assert marked_read.status_code == 200, marked_read.text
    assert marked_read.json()["read_at"] is not None
    assert client.get(
        "/api/notifications/unread-count",
        headers=landlord_headers,
    ).json() == {"unread_count": landlord_notification_count - 1}

    client.post("/api/auth/logout", headers=landlord_headers)
    reauthenticated_landlord = _login(client, "landlord@placeza.demo")
    persisted = client.get("/api/notifications", headers=reauthenticated_landlord)
    assert persisted.status_code == 200
    persisted_notice = next(
        notice for notice in persisted.json()
        if notice["id"] == landlord_match_notice["id"]
    )
    assert persisted_notice["read_at"] is not None

    with session_factory() as db:
        landlord = db.scalar(
            select(User).where(User.email == "landlord@placeza.demo")
        )
        assert landlord is not None
        db.add(
            Notification(
                recipient_id=landlord.id,
                event_key="orphaned-related-entity-test",
                notification_type="matching_opportunity",
                title="Unavailable opportunity",
                message="The related listing is no longer available.",
                related_entity_type="property_match",
                related_entity_id=999999,
            )
        )
        db.commit()
    orphaned_notice = client.get(
        "/api/notifications",
        headers=reauthenticated_landlord,
    )
    assert orphaned_notice.status_code == 200
    assert next(
        notice
        for notice in orphaned_notice.json()
        if notice["title"] == "Unavailable opportunity"
    )["target_url"] is None


def test_seller_decisions_notify_buyer_once_and_old_opportunity_is_not_openable(
    test_client, monkeypatch
):
    monkeypatch.setattr(
        requirement_matching_agent,
        "analyze_requirement",
        _analysis,
    )
    client, _session_factory = test_client
    buyer_headers = _login(client, "buyer@placeza.demo")
    landlord_headers = _login(client, "landlord@placeza.demo")
    submitted = _submit_requirement(client, buyer_headers)
    match = submitted["matches"][0]

    for payload in (
        {"decision": "accepted", "approved_fields": ["full_address"]},
        {"decision": "accepted", "approved_fields": ["full_address"]},
        {"decision": "rejected"},
        {
            "decision": "clarification_requested",
            "clarification_prompt": "Can you confirm the preferred move-in date?",
        },
    ):
        response = client.post(
            f"/api/seller-responses/matches/{match['id']}",
            headers=landlord_headers,
            json=payload,
        )
        assert response.status_code == 200, response.text

    buyer_notices = client.get("/api/notifications", headers=buyer_headers)
    assert buyer_notices.status_code == 200
    assert [notice["notification_type"] for notice in buyer_notices.json()] == [
        "seller_clarification_requested",
        "seller_rejected",
        "seller_accepted",
    ]
    assert all(
        notice["target_url"] == f"/matches?requirementId={submitted['id']}"
        for notice in buyer_notices.json()
    )

    clarification = client.post(
        f"/api/requirements/{submitted['id']}/clarify",
        headers=buyer_headers,
        json={"additional_details": "Please keep the same budget and locality."},
    )
    assert clarification.status_code == 200, clarification.text
    assert clarification.json()["current_revision_number"] == 2

    seller_notices = client.get("/api/notifications", headers=landlord_headers)
    old_match_notice = next(
        notice
        for notice in seller_notices.json()
        if notice["related_entity_id"] == match["id"]
    )
    assert old_match_notice["target_url"] is None

    stale_response = client.post(
        f"/api/seller-responses/matches/{match['id']}",
        headers=landlord_headers,
        json={"decision": "accepted"},
    )
    assert stale_response.status_code == 409
    assert len(client.get("/api/notifications", headers=buyer_headers).json()) == 3
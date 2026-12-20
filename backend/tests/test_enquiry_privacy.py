import json

from sqlalchemy import select

from app.agents import customer_management_agent
from app.agents import requirement_matching_agent
from app.agents.gemini_client import GeminiGenerationResult
from app.db.init_db import DEMO_PASSWORD
from app.db.models import AIActivityLog, Enquiry, User


_PRIVATE_VALUES = (
    "Aarav Nair",
    "+91-98000-11001",
    "aarav.private@example.test",
    "+1 (415) 555-2671",
    "1234 5678 9012",
    "82746291",
)


def _login(client, email: str) -> dict[str, str]:
    response = client.post(
        "/api/auth/login",
        json={"email": email, "password": DEMO_PASSWORD},
    )
    assert response.status_code == 200, response.text
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def _create_enquiry(client, buyer_headers, match_id=None):
    return client.post(
        "/api/enquiries",
        headers=buyer_headers,
        json={
            "property_id": 1,
            "match_id": match_id,
            "subject": "Question from Aarav Nair, call 9876543210",
            "message": (
                "My name is Aarav Nair. Call me at +1 (415) 555-2671 or email me "
                "at aarav.private@example.test. My Aadhaar is 1234 5678 9012 "
                "and user id is 82746291. My address is 24 Secret Street, "
                "Whitefield, Bengaluru."
            ),
        },
    )


def test_direct_enquiry_privacy_by_viewer_and_existing_workflow(
    test_client, monkeypatch
):
    client, session_factory = test_client
    buyer_headers = _login(client, "buyer@placeza.demo")
    landlord_headers = _login(client, "landlord@placeza.demo")
    other_buyer_headers = _login(client, "tenant@placeza.demo")
    admin_headers = _login(client, "admin@placeza.demo")

    created = _create_enquiry(client, buyer_headers)
    assert created.status_code == 201, created.text
    buyer_view = created.json()
    assert buyer_view["message"].startswith("My name is Aarav Nair")
    assert buyer_view["customer_name"].startswith("Aarav")
    assert buyer_view["customer_id"] is not None
    enquiry_id = buyer_view["id"]

    buyer_list = client.get("/api/enquiries", headers=buyer_headers)
    assert buyer_list.status_code == 200
    assert any(item["id"] == enquiry_id for item in buyer_list.json())

    seller_list = client.get("/api/enquiries", headers=landlord_headers)
    assert seller_list.status_code == 200, seller_list.text
    seller_view = next(
        item for item in seller_list.json() if item["id"] == enquiry_id
    )
    assert "customer_id" not in seller_view
    assert "customer_name" not in seller_view
    assert seller_view["subject"] != buyer_view["subject"]
    assert "Aarav Nair" not in seller_view["subject"]
    assert "9876543210" not in seller_view["subject"]
    assert "contact details redacted" in seller_view["message"]
    seller_serialized = json.dumps(seller_view)
    for private_value in _PRIVATE_VALUES:
        assert private_value not in seller_serialized
    assert "buyer@placeza.demo" not in seller_serialized
    assert "phone" not in seller_view
    assert "email" not in seller_view

    unauthorized_list = client.get(
        "/api/enquiries",
        headers=other_buyer_headers,
    )
    assert unauthorized_list.status_code == 200
    assert all(item["id"] != enquiry_id for item in unauthorized_list.json())
    unauthorized_reply = client.post(
        f"/api/enquiries/{enquiry_id}/reply",
        headers=other_buyer_headers,
        json={"status": "resolved", "reply_text": "Unauthorized reply attempt."},
    )
    assert unauthorized_reply.status_code == 403

    seller_reply = client.post(
        f"/api/enquiries/{enquiry_id}/reply",
        headers=landlord_headers,
        json={
            "status": "resolved",
            "reply_text": "The parking space is suitable for a standard SUV.",
        },
    )
    assert seller_reply.status_code == 200, seller_reply.text
    assert seller_reply.json()["status"] == "resolved"
    assert "customer_id" not in seller_reply.json()
    assert "customer_name" not in seller_reply.json()

    buyer_after_reply = client.get(
        "/api/enquiries",
        headers=buyer_headers,
    )
    buyer_enquiry_after_reply = next(
        item for item in buyer_after_reply.json() if item["id"] == enquiry_id
    )
    assert buyer_enquiry_after_reply["message"] == buyer_view["message"]
    assert buyer_enquiry_after_reply["reply_text"] == seller_reply.json()["reply_text"]

    admin_list = client.get("/api/enquiries", headers=admin_headers)
    assert admin_list.status_code == 200
    admin_view = next(
        item for item in admin_list.json() if item["id"] == enquiry_id
    )
    assert admin_view["customer_id"] == buyer_view["customer_id"]
    assert admin_view["message"] == buyer_view["message"]
    admin_reply = client.post(
        f"/api/enquiries/{enquiry_id}/reply",
        headers=admin_headers,
        json={"status": "in_progress", "reply_text": "Admin review recorded."},
    )
    assert admin_reply.status_code == 200
    assert admin_reply.json()["customer_id"] == buyer_view["customer_id"]

    with session_factory() as db:
        assert db.scalar(select(Enquiry).where(Enquiry.id == enquiry_id)) is not None
        buyer = db.scalar(select(User).where(User.email == "buyer@placeza.demo"))
        assert buyer is not None
        assert buyer_view["customer_id"] == buyer.id


def test_seller_customer_agent_summary_redacts_subject_and_ai_telemetry(
    test_client, monkeypatch
):
    client, session_factory = test_client
    buyer_headers = _login(client, "buyer@placeza.demo")
    landlord_headers = _login(client, "landlord@placeza.demo")
    created = _create_enquiry(client, buyer_headers)
    assert created.status_code == 201, created.text

    prompts = []

    def fake_gemini(prompt, system_instruction=None):
        prompts.append(prompt)
        return GeminiGenerationResult(
            ok=True,
            text="There is one open enquiry with contact details redacted.",
            provider="gemini",
            model_name="test-model",
            latency_ms=1,
        )

    monkeypatch.setattr(
        customer_management_agent,
        "generate_with_gemini",
        fake_gemini,
    )
    response = client.post(
        "/api/ai/coordinate",
        headers=landlord_headers,
        json={"task_type": "summarize_enquiries"},
    )
    assert response.status_code == 200, response.text
    result = response.json()["result"]
    assert "Aarav Nair" not in json.dumps(result)
    assert "9876543210" not in json.dumps(result)
    assert len(prompts) == 1
    for private_value in _PRIVATE_VALUES:
        assert private_value not in prompts[0]
    assert "buyer@placeza.demo" not in prompts[0]

    with session_factory() as db:
        seller = db.scalar(select(User).where(User.email == "landlord@placeza.demo"))
        assert seller is not None
        activity = db.scalar(
            select(AIActivityLog)
            .where(
                AIActivityLog.user_id == seller.id,
                AIActivityLog.task_type == "summarize_enquiries",
            )
            .order_by(AIActivityLog.id.desc())
        )
        assert activity is not None
        for private_value in _PRIVATE_VALUES:
            assert private_value not in activity.output_summary
        assert "buyer@placeza.demo" not in activity.output_summary


def test_seller_match_approval_does_not_disclose_buyer_identity_in_enquiry(
    test_client, monkeypatch
):
    client, _session_factory = test_client
    buyer_headers = _login(client, "buyer@placeza.demo")
    landlord_headers = _login(client, "landlord@placeza.demo")

    def analyze_requirement(_raw_text, explicit_mandatory=None):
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
                "mandatory_fields": explicit_mandatory or [],
                "missing_fields": [],
                "clarification_questions": [],
            },
            "ai_summary": "Temporary buyer-side criteria.",
            "provider": "deterministic_fallback",
            "model_name": None,
            "error_message": None,
            "latency_ms": 0,
        }

    monkeypatch.setattr(
        requirement_matching_agent,
        "analyze_requirement",
        analyze_requirement,
    )
    requirement = client.post(
        "/api/requirements",
        headers=buyer_headers,
        json={
            "raw_text": "2 BHK residential apartment for rent in Whitefield under 30000",
        },
    )
    assert requirement.status_code == 201, requirement.text
    matched_property = next(
        item
        for item in requirement.json()["matches"]
        if item["property_id"] == 1
    )
    accepted = client.post(
        f"/api/seller-responses/matches/{matched_property['id']}",
        headers=landlord_headers,
        json={"decision": "accepted", "approved_fields": ["full_address"]},
    )
    assert accepted.status_code == 200
    assert accepted.json()["disclosure"]["is_disclosed"] is True

    created = _create_enquiry(
        client,
        buyer_headers,
        match_id=matched_property["id"],
    )
    assert created.status_code == 201, created.text
    buyer_enquiry = created.json()
    seller_enquiries = client.get(
        "/api/enquiries",
        headers=landlord_headers,
    )
    assert seller_enquiries.status_code == 200
    seller_enquiry = next(
        item for item in seller_enquiries.json() if item["id"] == buyer_enquiry["id"]
    )
    assert "customer_id" not in seller_enquiry
    assert "customer_name" not in seller_enquiry
    assert "Aarav Nair" not in json.dumps(seller_enquiry)
    assert "aarav.private@example.test" not in json.dumps(seller_enquiry)
    assert "+1 (415) 555-2671" not in json.dumps(seller_enquiry)

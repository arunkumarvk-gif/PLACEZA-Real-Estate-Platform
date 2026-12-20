"""Privacy tests for seller-facing buyer requirement and match responses."""

import json

import pytest
from sqlalchemy import select

from app.agents import requirement_matching_agent
from app.db.init_db import DEMO_PASSWORD
from app.db.models import PropertyMatch, Requirement


_PRIVATE_MARKERS = (
    "UNIQUE_BUYER_NAME_391",
    "unique-buyer-391@example.test",
    "+91-98765-43210",
    "PRIVATE_SUMMARY_MARKER_391",
)


def _login(client, email: str) -> dict[str, str]:
    response = client.post(
        "/api/auth/login",
        json={"email": email, "password": DEMO_PASSWORD},
    )
    assert response.status_code == 200, response.text
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def _analyze_privacy_test_requirement(
    _raw_text,
    explicit_mandatory=None,
    criteria_overrides=None,
):
    criteria = {
        "property_category": "residential",
        "property_type": "residential_apartment",
        "transaction_type": "rent",
        "locality": "Whitefield",
        "city": "Bengaluru",
        "min_budget": 20000,
        "max_budget": 30000,
        "bedrooms": 2,
        "min_area_sqft": 1000,
        "furnishing": None,
        "preferences": ["parking"],
        "mandatory_fields": explicit_mandatory or [],
        "missing_fields": [],
        "clarification_questions": [],
    }
    criteria.update(criteria_overrides or {})
    return {
        "criteria": criteria,
        "ai_summary": "Private summary must not be used by sellers.",
        "provider": "test",
        "model_name": None,
        "error_message": None,
        "latency_ms": 0,
    }


def _submit_requirement(
    client,
    buyer_headers,
    mandatory_fields=None,
    raw_text=None,
):
    response = client.post(
        "/api/requirements",
        headers=buyer_headers,
        json={
            "raw_text": raw_text or (
                "I need a 2 BHK apartment for rent in Whitefield, Bengaluru, "
                "budget ₹20,000 to ₹30,000, at least 1,000 sqft, with parking. "
                "My name is UNIQUE_BUYER_NAME_391; email unique-buyer-391@example.test; "
                "phone +91-98765-43210."
            ),
            "mandatory_fields": mandatory_fields,
        },
    )
    assert response.status_code == 201, response.text
    return response.json()


def _find_match(response, requirement_id):
    return next(
        item
        for item in response.json()
        if item["requirement_id"] == requirement_id
    )


def _assert_no_private_markers(payload):
    serialized = json.dumps(payload)
    for marker in _PRIVATE_MARKERS:
        assert marker not in serialized


def test_seller_match_responses_use_structured_summary_and_hide_buyer_identity(
    test_client, monkeypatch
):
    client, session_factory = test_client
    monkeypatch.setattr(
        requirement_matching_agent,
        "analyze_requirement",
        _analyze_privacy_test_requirement,
    )
    buyer_headers = _login(client, "buyer@placeza.demo")
    seller_headers = _login(client, "landlord@placeza.demo")
    requirement = _submit_requirement(client, buyer_headers)
    requirement_id = requirement["id"]

    with session_factory() as db:
        row = db.scalar(select(Requirement).where(Requirement.id == requirement_id))
        assert row is not None
        row.ai_summary = "PRIVATE_SUMMARY_MARKER_391"
        db.commit()

    buyer_view = client.get(
        f"/api/requirements/{requirement_id}",
        headers=buyer_headers,
    )
    assert buyer_view.status_code == 200, buyer_view.text
    assert _PRIVATE_MARKERS[0] in buyer_view.json()["raw_text"]
    assert buyer_view.json()["customer_id"] is not None

    inbox_response = client.get("/api/matches/seller-inbox", headers=seller_headers)
    assert inbox_response.status_code == 200, inbox_response.text
    inbox_match = _find_match(inbox_response, requirement_id)
    summary = inbox_match["requirement_summary"]
    assert "Residential apartment" in summary
    assert "Transaction: Rent" in summary
    assert "Whitefield, Bengaluru" in summary
    assert "₹20,000–₹30,000" in summary
    assert "2 BHK" in summary
    assert "1,000 sq ft" in summary
    assert "parking" in summary
    assert "customer_alias" not in inbox_match
    assert "customer_id" not in inbox_match["disclosure"]
    assert "customer_id" not in inbox_match
    assert buyer_view.json()["criteria"]["min_budget"] == 20000
    assert buyer_view.json()["criteria"]["max_budget"] == 30000
    assert buyer_view.json()["criteria"]["bedrooms"] == 2
    assert buyer_view.json()["criteria"]["min_area_sqft"] == 1000
    _assert_no_private_markers(inbox_match)

    aggregate_response = client.get("/api/matches", headers=seller_headers)
    assert aggregate_response.status_code == 200, aggregate_response.text
    aggregate_match = _find_match(aggregate_response, requirement_id)
    assert "customer_alias" not in aggregate_match
    assert "customer_id" not in aggregate_match["disclosure"]
    _assert_no_private_markers(aggregate_match)

    detail_response = client.get(
        f"/api/matches/{inbox_match['id']}",
        headers=seller_headers,
    )
    assert detail_response.status_code == 200, detail_response.text
    _assert_no_private_markers(detail_response.json())
    assert "customer_alias" not in detail_response.json()
    assert "customer_id" not in detail_response.json()["disclosure"]

    decision_response = client.post(
        f"/api/seller-responses/matches/{inbox_match['id']}",
        headers=seller_headers,
        json={
            "decision": "clarification_requested",
            "clarification_prompt": "Could you confirm your preferred move-in date?",
        },
    )
    assert decision_response.status_code == 200, decision_response.text
    _assert_no_private_markers(decision_response.json())
    assert "customer_id" not in decision_response.json()["disclosure"]
    assert decision_response.json()["disclosure"]["is_disclosed"] is False

    disclosure_response = client.get(
        f"/api/disclosures/match/{inbox_match['id']}",
        headers=seller_headers,
    )
    assert disclosure_response.status_code == 200, disclosure_response.text
    assert "customer_id" not in disclosure_response.json()

    disclosures_response = client.get("/api/disclosures", headers=seller_headers)
    assert disclosures_response.status_code == 200, disclosures_response.text
    listed_disclosure = next(
        item
        for item in disclosures_response.json()
        if item["match_id"] == inbox_match["id"]
    )
    assert "customer_id" not in listed_disclosure

    admin_headers = _login(client, "admin@placeza.demo")
    admin_inbox = client.get("/api/matches/seller-inbox", headers=admin_headers)
    assert admin_inbox.status_code == 200, admin_inbox.text
    admin_inbox_match = _find_match(admin_inbox, requirement_id)
    assert "customer_id" not in admin_inbox_match["disclosure"]
    assert "customer_alias" not in admin_inbox_match
    _assert_no_private_markers(admin_inbox_match)

    admin_matches = client.get("/api/admin/matches", headers=admin_headers)
    assert admin_matches.status_code == 200, admin_matches.text
    admin_match = _find_match(admin_matches, requirement_id)
    assert admin_match["disclosure"]["customer_id"] == buyer_view.json()["customer_id"]
    assert "Aarav" in admin_match["customer_alias"]
    assert admin_match["requirement_summary"] == "PRIVATE_SUMMARY_MARKER_391"


def test_seller_match_details_ignore_untrusted_extracted_strings(
    test_client, monkeypatch
):
    client, session_factory = test_client

    def analyze_with_untrusted_criteria(raw_text, explicit_mandatory=None):
        return _analyze_privacy_test_requirement(
            raw_text,
            explicit_mandatory,
            {
                "locality": _PRIVATE_MARKERS[0],
                "preferred_localities": ["Whitefield"],
                "preferences": [_PRIVATE_MARKERS[1]],
            },
        )

    monkeypatch.setattr(
        requirement_matching_agent,
        "analyze_requirement",
        analyze_with_untrusted_criteria,
    )
    buyer_headers = _login(client, "buyer@placeza.demo")
    seller_headers = _login(client, "landlord@placeza.demo")
    requirement = _submit_requirement(client, buyer_headers)

    with session_factory() as db:
        row = db.scalar(select(Requirement).where(Requirement.id == requirement["id"]))
        assert row is not None
        row.ai_summary = _PRIVATE_MARKERS[3]
        matches = db.scalars(
            select(PropertyMatch).where(
                PropertyMatch.requirement_id == requirement["id"]
            )
        ).all()
        assert matches
        for match in matches:
            match.explanation = f"Injected phone number: {_PRIVATE_MARKERS[2]}"
            match.matched_criteria_json = json.dumps(
                [f"Injected email: {_PRIVATE_MARKERS[1]}"]
            )
            match.mismatched_criteria_json = json.dumps(
                [f"Injected name: {_PRIVATE_MARKERS[0]}"]
            )
        db.commit()

    inbox_response = client.get("/api/matches/seller-inbox", headers=seller_headers)
    assert inbox_response.status_code == 200, inbox_response.text
    match = _find_match(inbox_response, requirement["id"])
    _assert_no_private_markers(match)
    assert "UNIQUE_BUYER_NAME_391" not in match["requirement_summary"]
    assert match["matched_criteria"]
    assert match["explanation"].startswith("Close match:")
    assert all(
        "unique-buyer-391@example.test" not in item
        for item in match["matched_criteria"] + match["mismatched_criteria"]
    )


@pytest.mark.parametrize(
    ("mandatory_field", "criteria_overrides"),
    [
        ("locality", {"locality": None}),
        ("locality", {"locality": _PRIVATE_MARKERS[0]}),
        ("max_budget", {"min_budget": None, "max_budget": None}),
        ("property_type", {"property_type": "unsupported buyer value"}),
    ],
)
def test_missing_mandatory_values_require_clarification(
    test_client, monkeypatch, mandatory_field, criteria_overrides
):
    client, _ = test_client

    def analyze_with_missing_value(raw_text, explicit_mandatory=None):
        return _analyze_privacy_test_requirement(
            raw_text,
            explicit_mandatory,
            criteria_overrides,
        )

    monkeypatch.setattr(
        requirement_matching_agent,
        "analyze_requirement",
        analyze_with_missing_value,
    )
    buyer_headers = _login(client, "buyer@placeza.demo")
    requirement = _submit_requirement(
        client,
        buyer_headers,
        mandatory_fields=[mandatory_field],
    )
    assert requirement["status"] == "needs_clarification"
    assert requirement["matches"] == []
    assert mandatory_field in requirement["criteria"]["missing_fields"]
    assert requirement["clarification_questions"]


@pytest.mark.parametrize(
    ("field", "value", "raw_text"),
    [
        (
            "max_budget",
            9876543210,
            "I need a 2 BHK apartment for rent in Whitefield. "
            "My phone number is +91-98765-43210.",
        ),
        (
            "min_area_sqft",
            9876543210,
            "I need a 2 BHK apartment for rent in Whitefield. "
            "My phone number is +91-98765-43210.",
        ),
        (
            "max_budget",
            87654321,
            "I need a 2 BHK apartment for rent in Whitefield. "
            "My personal ID number is 87654321.",
        ),
    ],
)
def test_suspicious_mandatory_numeric_values_require_clarification(
    test_client, monkeypatch, field, value, raw_text
):
    client, _ = test_client

    def analyze_with_suspicious_value(text, explicit_mandatory=None):
        return _analyze_privacy_test_requirement(
            text,
            explicit_mandatory,
            {field: value},
        )

    monkeypatch.setattr(
        requirement_matching_agent,
        "analyze_requirement",
        analyze_with_suspicious_value,
    )
    buyer_headers = _login(client, "buyer@placeza.demo")
    requirement = _submit_requirement(
        client,
        buyer_headers,
        mandatory_fields=[field],
        raw_text=raw_text,
    )

    assert requirement["status"] == "needs_clarification"
    assert requirement["matches"] == []
    assert requirement["criteria"][field] is None
    assert field in requirement["criteria"]["missing_fields"]
    assert requirement["clarification_questions"]


def test_suspicious_numeric_values_are_not_returned_to_sellers(
    test_client, monkeypatch
):
    client, session_factory = test_client
    suspicious_phone_value = 9876543210
    raw_text = (
        "I need a 2 BHK apartment for rent in Whitefield, Bengaluru, "
        "at least 1,000 sqft, with parking. My phone number is +91-98765-43210."
    )

    def analyze_with_suspicious_optional_budget(text, explicit_mandatory=None):
        return _analyze_privacy_test_requirement(
            text,
            explicit_mandatory,
            {"max_budget": suspicious_phone_value},
        )

    monkeypatch.setattr(
        requirement_matching_agent,
        "analyze_requirement",
        analyze_with_suspicious_optional_budget,
    )
    buyer_headers = _login(client, "buyer@placeza.demo")
    seller_headers = _login(client, "landlord@placeza.demo")
    requirement = _submit_requirement(
        client,
        buyer_headers,
        raw_text=raw_text,
    )
    assert requirement["criteria"]["max_budget"] is None
    assert "max_budget" in requirement["criteria"]["missing_fields"]
    assert requirement["matches"]

    with session_factory() as db:
        matches = db.scalars(
            select(PropertyMatch).where(
                PropertyMatch.requirement_id == requirement["id"]
            )
        ).all()
        assert matches
        requirement_row = db.scalar(
            select(Requirement).where(Requirement.id == requirement["id"])
        )
        assert requirement_row is not None and requirement_row.criteria is not None
        requirement_row.criteria.max_budget = suspicious_phone_value
        requirement_row.criteria.missing_fields_json = json.dumps([])
        for match in matches:
            match.explanation = (
                "Untrusted numeric explanation: 919876543210 / 9876543210 / 87654321"
            )
            match.matched_criteria_json = json.dumps(
                ["Untrusted phone value: 9876543210"]
            )
            match.mismatched_criteria_json = json.dumps(
                ["Untrusted ID value: 87654321"]
            )
        db.commit()

    inbox_response = client.get("/api/matches/seller-inbox", headers=seller_headers)
    assert inbox_response.status_code == 200, inbox_response.text
    match = _find_match(inbox_response, requirement["id"])
    serialized = json.dumps(match)
    assert "919876543210" not in serialized
    assert "9876543210" not in serialized
    assert "87654321" not in serialized
    assert "Clarification required" in match["requirement_summary"]
    assert match["explanation"].startswith("Clarification required:")


def test_unsupported_mandatory_criteria_require_clarification(
    test_client, monkeypatch
):
    client, _ = test_client
    monkeypatch.setattr(
        requirement_matching_agent,
        "analyze_requirement",
        _analyze_privacy_test_requirement,
    )
    buyer_headers = _login(client, "buyer@placeza.demo")
    requirement = _submit_requirement(
        client,
        buyer_headers,
        mandatory_fields=["buyer_email"],
    )
    assert requirement["status"] == "needs_clarification"
    assert requirement["matches"] == []
    assert "unsupported_mandatory_criteria" in requirement["criteria"]["missing_fields"]
    assert "unsupported_mandatory_criteria" in requirement["criteria"]["mandatory_fields"]
    assert any("unsupported" in question for question in requirement["clarification_questions"])


def test_seller_summary_uses_revision_snapshot_when_live_criteria_are_missing(
    test_client, monkeypatch
):
    client, session_factory = test_client
    monkeypatch.setattr(
        requirement_matching_agent,
        "analyze_requirement",
        _analyze_privacy_test_requirement,
    )
    buyer_headers = _login(client, "buyer@placeza.demo")
    seller_headers = _login(client, "landlord@placeza.demo")
    requirement = _submit_requirement(client, buyer_headers)

    with session_factory() as db:
        row = db.scalar(select(Requirement).where(Requirement.id == requirement["id"]))
        assert row is not None and row.criteria is not None
        db.delete(row.criteria)
        row.ai_summary = None
        db.commit()

    inbox_response = client.get("/api/matches/seller-inbox", headers=seller_headers)
    assert inbox_response.status_code == 200, inbox_response.text
    match = _find_match(inbox_response, requirement["id"])
    assert "Whitefield, Bengaluru" in match["requirement_summary"]
    assert "₹20,000–₹30,000" in match["requirement_summary"]
    assert "2 BHK" in match["requirement_summary"]
    _assert_no_private_markers(match)
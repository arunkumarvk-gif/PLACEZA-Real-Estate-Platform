import json

from sqlalchemy import func, select
from sqlalchemy.orm import joinedload

from app.agents import requirement_matching_agent
from app.db.init_db import DEMO_PASSWORD
from app.db.models import (
    DisclosureRecord,
    Property,
    PropertyMatch,
    Requirement,
    RequirementRevision,
    SellerResponse,
    User,
)
from app.services.matching_engine import run_matching_for_requirement


def _login(client, email: str) -> dict[str, str]:
    response = client.post(
        "/api/auth/login",
        json={"email": email, "password": DEMO_PASSWORD},
    )
    assert response.status_code == 200, response.text
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def _analysis(_raw_text, explicit_mandatory=None, *, invalid=False):
    criteria = {
        "property_category": "residential",
        "property_type": "residential_apartment",
        "transaction_type": "rent",
        "locality": None if invalid else "Whitefield",
        "city": "Bengaluru",
        "min_budget": 20000,
        "max_budget": None if invalid else 30000,
        "bedrooms": None if invalid else 2,
        "min_area_sqft": 800,
        "furnishing": None,
        "preferences": ["parking"],
        "mandatory_fields": explicit_mandatory or ["locality", "max_budget", "bedrooms"],
        "missing_fields": ["locality", "max_budget", "bedrooms"] if invalid else [],
        "clarification_questions": [],
    }
    return {
        "criteria": criteria,
        "ai_summary": "Buyer-visible revision summary.",
        "provider": "deterministic_fallback",
        "model_name": None,
        "error_message": None,
        "latency_ms": 0,
    }


def _submit(client, buyer_headers):
    response = client.post(
        "/api/requirements",
        headers=buyer_headers,
        json={
            "raw_text": (
                "I need a 2 BHK residential apartment for rent in Whitefield "
                "between ₹20,000 and ₹30,000."
            ),
            "mandatory_fields": ["locality", "max_budget", "bedrooms"],
        },
    )
    assert response.status_code == 201, response.text
    return response.json()


def test_valid_clarification_isolates_matches_responses_and_disclosure(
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
    submitted = _submit(client, buyer_headers)
    old_match = submitted["matches"][0]

    accepted = client.post(
        f"/api/seller-responses/matches/{old_match['id']}",
        headers=landlord_headers,
        json={"decision": "accepted", "approved_fields": ["full_address"]},
    )
    assert accepted.status_code == 200, accepted.text
    assert accepted.json()["revision_number"] == 1
    assert accepted.json()["property"]["full_address"] is not None

    clarified = client.post(
        f"/api/requirements/{submitted['id']}/clarify",
        headers=buyer_headers,
        json={"additional_details": "Please keep the same locality and budget."},
    )
    assert clarified.status_code == 200, clarified.text
    revised = clarified.json()
    assert revised["current_revision_number"] == 2
    assert revised["status"] == "matched"

    new_match = next(
        match
        for match in revised["matches"]
        if match["property_id"] == old_match["property_id"]
    )
    assert new_match["id"] != old_match["id"]
    assert new_match["revision_number"] == 2
    assert new_match["status"] == "pending_seller"
    assert new_match["responses"] == []
    assert new_match["disclosure"]["is_disclosed"] is False

    with session_factory() as db:
        requirement = db.scalar(
            select(Requirement)
            .options(joinedload(Requirement.revisions))
            .where(Requirement.id == submitted["id"])
        )
        matches = db.scalars(
            select(PropertyMatch)
            .options(
                joinedload(PropertyMatch.revision),
                joinedload(PropertyMatch.disclosure),
            )
            .where(
                PropertyMatch.requirement_id == submitted["id"],
                PropertyMatch.property_id == old_match["property_id"],
            )
            .order_by(PropertyMatch.id)
        ).all()
        assert requirement is not None
        assert [revision.revision_number for revision in requirement.revisions] == [1, 2]
        assert requirement.revisions[0].raw_text == submitted["raw_text"]
        assert requirement.revisions[1].raw_text == revised["raw_text"]
        assert json.loads(
            requirement.revisions[0].criteria_snapshot_json
        )["locality"] == "Whitefield"
        assert [match.revision.revision_number for match in matches] == [1, 2]
        historical_match = matches[0]
        assert historical_match.status == "superseded"
        assert historical_match.responses[0].decision == "accepted"
        assert historical_match.disclosure.is_disclosed is False
        assert historical_match.disclosure.revoked_at is not None

        # Simulate stale legacy state to prove the current-revision guard is independent
        # of the ordinary superseded-status and revocation checks.
        historical_match.status = "accepted"
        historical_match.disclosure.is_disclosed = True
        historical_match.disclosure.revoked_at = None
        historical_match.disclosure.approved_fields_json = json.dumps(["full_address"])
        db.commit()

    historical_detail = client.get(
        f"/api/matches/{old_match['id']}",
        headers=buyer_headers,
    )
    assert historical_detail.status_code == 200
    assert historical_detail.json()["revision_number"] == 1
    assert historical_detail.json()["property"]["full_address"] is None

    property_detail = client.get(
        f"/api/properties/{old_match['property_id']}",
        headers=buyer_headers,
    )
    assert property_detail.status_code == 200
    assert property_detail.json()["full_address"] is None

    stale_decision = client.post(
        f"/api/seller-responses/matches/{old_match['id']}",
        headers=landlord_headers,
        json={"decision": "rejected"},
    )
    assert stale_decision.status_code == 409

    history = client.get("/api/seller-responses/history", headers=landlord_headers)
    assert history.status_code == 200
    old_response = next(
        response
        for response in history.json()
        if response["match_id"] == old_match["id"]
    )
    assert old_response["revision_number"] == 1

    with session_factory() as db:
        requirement = db.scalar(
            select(Requirement)
            .options(joinedload(Requirement.criteria))
            .where(Requirement.id == submitted["id"])
        )
        assert requirement is not None
        first_run = run_matching_for_requirement(db, requirement)
        first_ids = {match.id for match in first_run}
        second_run = run_matching_for_requirement(db, requirement)
        assert {match.id for match in second_run} == first_ids
        current_count = db.scalar(
            select(func.count()).select_from(PropertyMatch).where(
                PropertyMatch.requirement_id == submitted["id"],
                PropertyMatch.revision_id
                == db.scalar(
                    select(RequirementRevision.id).where(
                        RequirementRevision.requirement_id == submitted["id"],
                        RequirementRevision.revision_number == 2,
                    )
                ),
            )
        )
        assert current_count == len(first_ids)
        db.commit()


def test_invalid_clarification_keeps_old_history_but_returns_no_current_matches(
    test_client, monkeypatch
):
    analyses = iter(
        [
            {"invalid": False},
            {"invalid": True},
        ]
    )
    monkeypatch.setattr(
        requirement_matching_agent,
        "analyze_requirement",
        lambda raw_text, explicit_mandatory=None: _analysis(
            raw_text,
            explicit_mandatory,
            invalid=next(analyses)["invalid"],
        ),
    )
    client, session_factory = test_client
    buyer_headers = _login(client, "buyer@placeza.demo")
    submitted = _submit(client, buyer_headers)
    old_match_ids = {match["id"] for match in submitted["matches"]}
    assert old_match_ids

    clarified = client.post(
        f"/api/requirements/{submitted['id']}/clarify",
        headers=buyer_headers,
        json={"additional_details": "I still need this."},
    )
    assert clarified.status_code == 200, clarified.text
    revised = clarified.json()
    assert revised["current_revision_number"] == 2
    assert revised["status"] == "needs_clarification"
    assert revised["matches"] == []

    with session_factory() as db:
        revisions = db.scalars(
            select(RequirementRevision)
            .where(RequirementRevision.requirement_id == submitted["id"])
            .order_by(RequirementRevision.revision_number)
        ).all()
        matches = db.scalars(
            select(PropertyMatch)
            .where(PropertyMatch.requirement_id == submitted["id"])
        ).all()
        disclosures = db.scalars(
            select(DisclosureRecord).where(
                DisclosureRecord.match_id.in_(old_match_ids)
            )
        ).all()
        assert [revision.revision_number for revision in revisions] == [1, 2]
        assert {match.id for match in matches} == old_match_ids
        assert all(match.status == "superseded" for match in matches)
        assert len(disclosures) == len(old_match_ids)

        current_snapshot = json.loads(revisions[1].criteria_snapshot_json)
        assert current_snapshot["locality"] is None
        assert current_snapshot["max_budget"] is None
        assert current_snapshot["bedrooms"] is None


def test_disclosure_requires_a_current_seller_acceptance_response(
    test_client, monkeypatch
):
    monkeypatch.setattr(
        requirement_matching_agent,
        "analyze_requirement",
        _analysis,
    )
    client, session_factory = test_client
    buyer_headers = _login(client, "buyer@placeza.demo")
    requirement = _submit(client, buyer_headers)
    match_data = requirement["matches"][0]

    with session_factory() as db:
        match = db.scalar(
            select(PropertyMatch)
            .options(
                joinedload(PropertyMatch.disclosure),
                joinedload(PropertyMatch.revision),
            )
            .where(PropertyMatch.id == match_data["id"])
        )
        seller = db.scalar(
            select(User).where(User.email == "landlord@placeza.demo")
        )
        assert match is not None and match.disclosure is not None and seller is not None
        match.status = "accepted"
        match.disclosure.is_disclosed = True
        match.disclosure.approved_by_user_id = seller.id
        match.disclosure.approved_fields_json = json.dumps(["full_address"])
        db.commit()

    match_detail = client.get(
        f"/api/matches/{match_data['id']}",
        headers=buyer_headers,
    )
    assert match_detail.status_code == 200
    assert match_detail.json()["property"]["full_address"] is None

    property_detail = client.get(
        f"/api/properties/{match_data['property_id']}",
        headers=buyer_headers,
    )
    assert property_detail.status_code == 200
    assert property_detail.json()["full_address"] is None


def test_inactive_and_mismatched_property_disclosures_remain_restricted(
    test_client, monkeypatch
):
    monkeypatch.setattr(
        requirement_matching_agent,
        "analyze_requirement",
        _analysis,
    )
    client, session_factory = test_client
    buyer_headers = _login(client, "buyer@placeza.demo")
    requirement = _submit(client, buyer_headers)
    match_data = requirement["matches"][0]

    with session_factory() as db:
        match = db.scalar(
            select(PropertyMatch)
            .options(
                joinedload(PropertyMatch.disclosure),
                joinedload(PropertyMatch.property),
                joinedload(PropertyMatch.revision),
            )
            .where(PropertyMatch.id == match_data["id"])
        )
        seller = db.scalar(
            select(User).where(User.email == "landlord@placeza.demo")
        )
        other_property = db.scalar(
            select(Property).where(
                Property.id != match_data["property_id"],
                Property.listing_status == "active",
            )
        )
        assert (
            match is not None
            and match.disclosure is not None
            and match.property is not None
            and seller is not None
            and other_property is not None
        )
        match.status = "accepted"
        match.disclosure.is_disclosed = True
        match.disclosure.approved_by_user_id = seller.id
        match.disclosure.approved_fields_json = json.dumps(["full_address"])
        match.property.listing_status = "inactive"
        db.add(
            SellerResponse(
                match_id=match.id,
                responder_id=seller.id,
                decision="accepted",
                approved_fields_json=json.dumps(["full_address"]),
            )
        )
        db.commit()
        other_property_id = other_property.id

    match_detail = client.get(
        f"/api/matches/{match_data['id']}",
        headers=buyer_headers,
    )
    assert match_detail.status_code == 200
    assert match_detail.json()["property"]["full_address"] is None
    assert (
        match_detail.json()["property"]["disclosure_status"]
        == "restricted_inactive_listing"
    )
    comparison = client.post(
        "/api/compare",
        headers=buyer_headers,
        json={"property_ids": [match_data["property_id"], other_property_id]},
    )
    assert comparison.status_code == 200
    inactive_result = next(
        prop
        for prop in comparison.json()["properties"]
        if prop["id"] == match_data["property_id"]
    )
    assert inactive_result["full_address"] is None

    with session_factory() as db:
        match = db.scalar(
            select(PropertyMatch)
            .options(joinedload(PropertyMatch.disclosure), joinedload(PropertyMatch.property))
            .where(PropertyMatch.id == match_data["id"])
        )
        assert match is not None and match.disclosure is not None
        match.property.listing_status = "active"
        match.disclosure.property_id = other_property_id
        db.commit()

    match_detail = client.get(
        f"/api/matches/{match_data['id']}",
        headers=buyer_headers,
    )
    assert match_detail.status_code == 200
    assert match_detail.json()["property"]["full_address"] is None

    mismatched_property_detail = client.get(
        f"/api/properties/{other_property_id}",
        headers=buyer_headers,
    )
    assert mismatched_property_detail.status_code == 200
    assert mismatched_property_detail.json()["full_address"] is None

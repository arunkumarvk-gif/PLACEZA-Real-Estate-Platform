import json
from types import SimpleNamespace

from sqlalchemy import select
from sqlalchemy.orm import selectinload

from app.agents import requirement_matching_agent
from app.db.init_db import DEMO_PASSWORD
from app.db.models import (
    Property,
    PropertyMatch,
    Requirement,
    RequirementRevision,
    User,
)
from app.services.localities import (
    extract_known_localities,
    extract_unsupported_locality_mentions,
)


def _login(client, email):
    response = client.post(
        "/api/auth/login",
        json={"email": email, "password": DEMO_PASSWORD},
    )
    assert response.status_code == 200, response.text
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def _analysis(_raw_text, explicit_mandatory=None, preferred_localities=None):
    localities = (
        ["Whitefield"] if preferred_localities is None else preferred_localities
    )
    return {
        "criteria": {
            "property_category": "residential",
            "property_type": "residential_apartment",
            "transaction_type": "rent",
            "locality": localities[0] if localities else None,
            "preferred_localities": localities,
            "invalid_preferred_localities": [],
            "city": "Bengaluru",
            "min_budget": None,
            "max_budget": 30000,
            "bedrooms": 2,
            "min_area_sqft": 800,
            "furnishing": None,
            "preferences": [],
            "mandatory_fields": explicit_mandatory or ["locality"],
            "missing_fields": [],
            "clarification_questions": [],
        },
        "ai_summary": "Residential apartment for rent",
        "provider": "deterministic_fallback",
        "model_name": None,
        "error_message": None,
        "latency_ms": 0,
    }


def test_extraction_finds_multiple_canonical_localities_and_unknowns(monkeypatch):
    monkeypatch.setattr(
        requirement_matching_agent,
        "generate_with_gemini",
        lambda *_args, **_kwargs: SimpleNamespace(
            ok=False,
            text=None,
            provider=None,
            model_name=None,
            error_message="Unavailable",
            latency_ms=0,
        ),
    )
    text = "I need an apartment for rent in Whitefield or Brookfield and HSR Layout"
    result = requirement_matching_agent.analyze_requirement(text)

    assert extract_known_localities(text) == [
        "Whitefield",
        "Brookefield",
        "HSR Layout",
    ]
    assert result["criteria"]["preferred_localities"] == [
        "Whitefield",
        "Brookefield",
        "HSR Layout",
    ]
    assert result["criteria"]["locality"] == "Whitefield"
    assert extract_known_localities("Looking for a flat in H.S.R. Layout") == [
        "HSR Layout"
    ]
    assert extract_unsupported_locality_mentions(
        "I need an apartment for rent in Whitefield or Fakeville under 30000"
    ) == ["Fakeville"]
    assert extract_unsupported_locality_mentions(
        "I need an apartment in Whitefield near ITPL"
    ) == []
    assert extract_unsupported_locality_mentions(
        "I need an apartment near Fakeville"
    ) == ["Fakeville"]


def test_unknown_explicit_locality_requires_clarification(test_client, monkeypatch):
    monkeypatch.setattr(
        requirement_matching_agent,
        "generate_with_gemini",
        lambda *_args, **_kwargs: SimpleNamespace(
            ok=False,
            text=None,
            provider=None,
            model_name=None,
            error_message="Unavailable",
            latency_ms=0,
        ),
    )
    client, session_factory = test_client
    buyer_headers = _login(client, "buyer@placeza.demo")
    response = client.post(
        "/api/requirements",
        headers=buyer_headers,
        json={
            "raw_text": "I need a 2 BHK apartment for rent in Fakeville",
            "preferred_localities": ["Fakeville"],
        },
    )

    assert response.status_code == 201, response.text
    result = response.json()
    assert result["status"] == "needs_clarification"
    assert result["matches"] == []
    assert result["criteria"]["preferred_localities"] == []
    assert any("unsupported" in question for question in result["clarification_questions"])
    with session_factory() as db:
        requirement = db.scalar(
            select(Requirement).options(selectinload(Requirement.criteria))
        )
        assert requirement is not None and requirement.criteria is not None
        assert requirement.criteria.preferred_localities_json == "[]"
        assert "unsupported_preferred_localities" in json.loads(
            requirement.criteria.missing_fields_json
        )


def test_multiple_locality_submission_clarification_and_seller_summary(
    test_client, monkeypatch
):
    monkeypatch.setattr(requirement_matching_agent, "analyze_requirement", _analysis)
    client, session_factory = test_client
    buyer_headers = _login(client, "buyer@placeza.demo")
    landlord_headers = _login(client, "landlord@placeza.demo")

    with session_factory() as db:
        landlord = db.scalar(select(User).where(User.email == "landlord@placeza.demo"))
        properties = db.scalars(
            select(Property)
            .where(
                Property.property_category == "residential",
                Property.property_type == "residential_apartment",
                Property.transaction_type == "rent",
                Property.listing_status == "active",
            )
            .order_by(Property.id)
            .limit(2)
        ).all()
        assert landlord is not None and len(properties) == 2
        for prop, locality in zip(properties, ("Whitefield", "Hebbal")):
            prop.locality = locality
            prop.city = "Bengaluru"
            prop.price = 25000
            prop.bedrooms = 2
            prop.area_sqft = 1200
            prop.owner_id = landlord.id
        db.commit()
        selected_property_ids = {prop.id for prop in properties}

    submitted = client.post(
        "/api/requirements",
        headers=buyer_headers,
        json={
            "raw_text": (
                "I need a residential 2 BHK apartment for rent in Bengaluru."
            ),
            "mandatory_fields": ["locality"],
            "preferred_localities": [
                "Whitefield",
                "Brookfield",
                "Brookefield",
                "Hebbal",
            ],
        },
    )
    assert submitted.status_code == 201, submitted.text
    initial = submitted.json()
    assert initial["criteria"]["preferred_localities"] == [
        "Whitefield",
        "Brookefield",
        "Hebbal",
    ]
    assert initial["criteria"]["locality"] == "Whitefield"
    assert initial["matches"]
    assert all(
        match["property"]["locality"] in initial["criteria"]["preferred_localities"]
        for match in initial["matches"]
    )
    assert selected_property_ids.issubset(
        {match["property_id"] for match in initial["matches"]}
    )
    assert all(match["property"]["full_address"] is None for match in initial["matches"])

    seller_inbox = client.get("/api/matches/seller-inbox", headers=landlord_headers)
    assert seller_inbox.status_code == 200, seller_inbox.text
    seller_matches = [
        match
        for match in seller_inbox.json()
        if match["requirement_id"] == initial["id"]
    ]
    assert seller_matches
    assert all(
        "Preferred locations: Whitefield, Brookefield, Hebbal"
        in match["requirement_summary"]
        for match in seller_matches
    )

    original_match = next(
        match for match in initial["matches"] if match["property_id"] in selected_property_ids
    )
    accepted = client.post(
        f"/api/seller-responses/matches/{original_match['id']}",
        headers=landlord_headers,
        json={"decision": "accepted", "approved_fields": ["full_address"]},
    )
    assert accepted.status_code == 200, accepted.text

    clarified = client.post(
        f"/api/requirements/{initial['id']}/clarify",
        headers=buyer_headers,
        json={
            "additional_details": "Please update my preferred locality choices.",
            "preferred_localities": [
                "Hebbal",
                "H.S.R. Layout",
                "HSR Layout",
                "Whitefield",
            ],
        },
    )
    assert clarified.status_code == 200, clarified.text
    revised = clarified.json()
    assert revised["current_revision_number"] == 2
    assert revised["criteria"]["preferred_localities"] == [
        "Hebbal",
        "HSR Layout",
        "Whitefield",
    ]

    revised_same_property = next(
        match
        for match in revised["matches"]
        if match["property_id"] == original_match["property_id"]
    )
    assert revised_same_property["id"] != original_match["id"]
    assert revised_same_property["revision_number"] == 2
    assert revised_same_property["status"] == "pending_seller"
    assert revised_same_property["responses"] == []
    assert revised_same_property["property"]["full_address"] is None

    old_match_detail = client.get(
        f"/api/matches/{original_match['id']}",
        headers=buyer_headers,
    )
    assert old_match_detail.status_code == 200
    assert old_match_detail.json()["property"]["full_address"] is None
    with session_factory() as db:
        old_match = db.scalar(
            select(PropertyMatch)
            .options(
                selectinload(PropertyMatch.responses),
                selectinload(PropertyMatch.disclosure),
            )
            .where(PropertyMatch.id == original_match["id"])
        )
        current_requirement = db.get(Requirement, initial["id"])
        assert old_match is not None and old_match.disclosure is not None
        assert current_requirement is not None
        assert old_match.status == "superseded"
        assert old_match.responses[0].decision == "accepted"
        assert old_match.disclosure.revoked_at is not None
        assert json.loads(current_requirement.criteria.preferred_localities_json) == [
            "Hebbal",
            "HSR Layout",
            "Whitefield",
        ]
        revisions = db.scalars(
            select(RequirementRevision)
            .where(RequirementRevision.requirement_id == initial["id"])
            .order_by(RequirementRevision.revision_number)
        ).all()
        assert len(revisions) == 2
        assert json.loads(revisions[0].criteria_snapshot_json)[
            "preferred_localities_json"
        ] == json.dumps(["Whitefield", "Brookefield", "Hebbal"])
        assert json.loads(revisions[1].criteria_snapshot_json)[
            "preferred_localities_json"
        ] == json.dumps(["Hebbal", "HSR Layout", "Whitefield"])

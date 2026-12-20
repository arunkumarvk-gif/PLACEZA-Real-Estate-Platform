"""Comprehensive backend tests covering auth, RBAC, matching, approval, disclosure, AI & docs."""

from sqlalchemy import select

from app.agents import requirement_matching_agent
from app.db.init_db import DEMO_PASSWORD
from app.db.models import (
    AIActivityLog,
    AuditLog,
    DisclosureRecord,
    PropertyMatch,
    Requirement,
    SellerResponse,
    User,
)


def _login(client, email: str, password: str = DEMO_PASSWORD) -> dict[str, str]:
    resp = client.post("/api/auth/login", json={"email": email, "password": password})
    assert resp.status_code == 200, resp.text
    token = resp.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_health_endpoint(test_client):
    client, _ = test_client
    resp = client.get("/api/health")
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "ok"
    assert data["database_connected"] is True


def test_registration_password_hashing_login_and_logout(test_client):
    client, session_factory = test_client

    reg = client.post(
        "/api/auth/register",
        json={
            "full_name": "Karthik Hegde",
            "email": "karthik@example.com",
            "phone": "+91-99000-12345",
            "password": "StrongPassword!123",
            "role": "buyer",
            "city": "Bengaluru",
        },
    )
    assert reg.status_code == 201, reg.text
    token = reg.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # Password must be stored as bcrypt hash, never plaintext
    with session_factory() as db:
        user = db.scalar(select(User).where(User.email == "karthik@example.com"))
        assert user is not None
        assert user.password_hash != "StrongPassword!123"
        assert user.password_hash.startswith("$2b$")

    # /me succeeds before logout
    me = client.get("/api/auth/me", headers=headers)
    assert me.status_code == 200
    assert me.json()["role"] == "buyer"

    # Logout invalidates previous token
    out = client.post("/api/auth/logout", headers=headers)
    assert out.status_code == 200
    me_after = client.get("/api/auth/me", headers=headers)
    assert me_after.status_code == 401


def test_role_based_access_restrictions(test_client):
    client, _ = test_client
    buyer_headers = _login(client, "buyer@placeza.demo")
    seller_headers = _login(client, "seller@placeza.demo")
    admin_headers = _login(client, "admin@placeza.demo")

    # Buyer cannot create property listings
    create_resp = client.post(
        "/api/properties",
        headers=buyer_headers,
        json={
            "title": "Unauthorized Buyer Listing",
            "description": "Buyers must not be allowed to publish listings.",
            "property_category": "residential",
            "property_type": "residential_apartment",
            "transaction_type": "sale",
            "locality": "Whitefield",
            "full_address": "Secret 123, Whitefield",
            "price": 5000000,
            "bedrooms": 2,
            "bathrooms": 2,
            "area_sqft": 1000,
        },
    )
    assert create_resp.status_code == 403

    # Non-admin cannot access admin stats
    assert client.get("/api/admin/stats", headers=buyer_headers).status_code == 403
    assert client.get("/api/admin/stats", headers=seller_headers).status_code == 403
    assert client.get("/api/admin/stats", headers=admin_headers).status_code == 200


def test_property_creation_search_and_compare_hide_restricted_fields(test_client):
    client, _ = test_client
    seller_headers = _login(client, "seller@placeza.demo")
    buyer_headers = _login(client, "buyer@placeza.demo")

    created = client.post(
        "/api/properties",
        headers=seller_headers,
        json={
            "title": "2 BHK Bright Corner Flat in Koramangala",
            "description": "Newly listed residential apartment in Koramangala 3rd Block with lift and parking.",
            "property_category": "residential",
            "property_type": "residential_apartment",
            "transaction_type": "sale",
            "locality": "Koramangala",
            "landmark": "Near BDA Complex",
            "full_address": "Flat 999, Secret Lane, Koramangala 3rd Block, Bengaluru",
            "owner_contact_note": "Private Seller Phone: +91-99999-88888",
            "viewing_instructions": "Gate code #4567",
            "price": 12500000,
            "bedrooms": 2,
            "bathrooms": 2,
            "area_sqft": 1300,
            "furnishing": "semi_furnished",
            "amenities": ["Lift", "Parking"],
        },
    )
    assert created.status_code == 201, created.text
    prop_id = created.json()["id"]
    # Owner sees their own full_address
    assert created.json()["full_address"] is not None

    # Buyer searching or viewing property detail MUST NOT see restricted fields
    detail = client.get(f"/api/properties/{prop_id}", headers=buyer_headers)
    assert detail.status_code == 200
    body = detail.json()
    assert body["full_address"] is None
    assert body["owner_contact_note"] is None
    assert body["viewing_instructions"] is None
    assert body["disclosure_status"] == "restricted_pending_seller_approval"

    search = client.get("/api/search?locality=Koramangala", headers=buyer_headers)
    assert search.status_code == 200
    assert any(p["id"] == prop_id for p in search.json())
    assert all(p["full_address"] is None for p in search.json())

    # Compare must also keep restricted fields masked
    cmp_resp = client.post(
        "/api/compare",
        headers=buyer_headers,
        json={"property_ids": [prop_id, 1]},
    )
    assert cmp_resp.status_code == 200
    assert all(p["full_address"] is None for p in cmp_resp.json()["properties"])


def test_search_returns_successful_empty_list_when_no_properties_match(test_client):
    client, _ = test_client

    response = client.get(
        "/api/search",
        params={"locality": "No matching Bengaluru locality"},
    )

    assert response.status_code == 200
    assert response.json() == []


def test_exact_vs_close_matching_and_mandatory_enforcement(test_client):
    client, _ = test_client
    tenant_headers = _login(client, "tenant@placeza.demo")

    # Whitefield 2 BHK rent ₹20k-₹30k -> should yield exact match (₹26k Whitefield) BEFORE close matches (₹32.5k Whitefield, ₹24.5k Brookefield)
    req_resp = client.post(
        "/api/requirements",
        headers=tenant_headers,
        json={
            "raw_text": (
                "I need a 2 BHK residential apartment for rent in Whitefield, Bengaluru, "
                "with a monthly budget between ₹20,000 and ₹30,000."
            )
        },
    )
    assert req_resp.status_code == 201, req_resp.text
    data = req_resp.json()
    assert data["criteria"]["transaction_type"] == "rent"
    assert data["criteria"]["property_category"] == "residential"
    assert data["criteria"]["locality"] == "Whitefield"
    assert data["criteria"]["bedrooms"] == 2
    assert data["criteria"]["min_budget"] == 20000
    assert data["criteria"]["max_budget"] == 30000

    matches = data["matches"]
    assert len(matches) >= 2
    assert matches[0]["match_type"] == "exact"
    assert matches[0]["property"]["locality"] == "Whitefield"
    assert 20000 <= matches[0]["property"]["price"] <= 30000
    # Verify exact matches always precede close matches and no sale/commercial leaks in
    seen_close = False
    for m in matches:
        assert m["property"]["transaction_type"] == "rent"
        assert m["property"]["property_category"] == "residential"
        assert m["property"]["full_address"] is None
        if m["match_type"] == "close":
            seen_close = True
        elif seen_close:
            raise AssertionError("Exact match appeared after a close match!")

    # Mandatory criteria enforcement: mark locality & max_budget mandatory -> close matches outside Whitefield or >30k excluded
    strict_resp = client.post(
        "/api/requirements",
        headers=tenant_headers,
        json={
            "raw_text": "2 BHK residential apartment for rent in Whitefield under ₹30,000",
            "mandatory_fields": ["locality", "max_budget"],
        },
    )
    assert strict_resp.status_code == 201
    strict_matches = strict_resp.json()["matches"]
    assert len(strict_matches) == 1
    assert strict_matches[0]["match_type"] == "exact"
    assert strict_matches[0]["property"]["locality"] == "Whitefield"
    assert strict_matches[0]["property"]["price"] <= 30000


def test_incomplete_requirement_triggers_clarification_flow(test_client):
    client, _ = test_client
    buyer_headers = _login(client, "buyer@placeza.demo")

    resp = client.post(
        "/api/requirements",
        headers=buyer_headers,
        json={"raw_text": "Looking for something nice near metro"},
    )
    assert resp.status_code == 201
    data = resp.json()
    assert data["status"] == "needs_clarification"
    assert len(data["clarification_questions"]) >= 2
    assert data["matches"] == []

    # Provide clarification -> re-runs matching cleanly
    clarified = client.post(
        f"/api/requirements/{data['id']}/clarify",
        headers=buyer_headers,
        json={"additional_details": "2 BHK residential apartment for sale in HSR Layout under 1.1 Cr"},
    )
    assert clarified.status_code == 200
    assert clarified.json()["status"] == "matched"
    assert len(clarified.json()["matches"]) >= 1


def test_invalid_clarification_preserves_history_and_valid_revision_requires_new_approval(
    test_client, monkeypatch
):
    client, session_factory = test_client
    buyer_headers = _login(client, "buyer@placeza.demo")
    landlord_headers = _login(client, "landlord@placeza.demo")
    analysis_count = 0

    def analyze_requirement(_raw_text, explicit_mandatory=None):
        nonlocal analysis_count
        analysis_count += 1
        if analysis_count == 2:
            locality = None
        elif analysis_count == 3:
            locality = " White   Field "
        else:
            locality = "Whitefield"
        criteria = {
            "property_category": "residential",
            "property_type": "residential_apartment",
            "transaction_type": "rent",
            "locality": locality,
            "city": "Bengaluru",
            "min_budget": 20000,
            "max_budget": 30000,
            "bedrooms": 2,
            "min_area_sqft": 1000,
            "furnishing": None,
            "preferences": [],
            "mandatory_fields": explicit_mandatory or [],
            "missing_fields": [],
            "clarification_questions": [],
        }
        return {
            "criteria": criteria,
            "ai_summary": "Structured test requirement",
            "provider": "test",
            "model_name": None,
            "error_message": None,
            "latency_ms": 0,
        }

    monkeypatch.setattr(requirement_matching_agent, "analyze_requirement", analyze_requirement)
    submitted = client.post(
        "/api/requirements",
        headers=buyer_headers,
        json={
            "raw_text": (
                "I need a 2 BHK residential apartment for rent in Whitefield "
                "under ₹30,000."
            ),
            "mandatory_fields": ["locality", "max_budget"],
        },
    )
    assert submitted.status_code == 201, submitted.text
    requirement_id = submitted.json()["id"]
    assert submitted.json()["matches"]

    seller_inbox = client.get("/api/matches/seller-inbox", headers=landlord_headers)
    seller_match = next(
        item
        for item in seller_inbox.json()
        if item["requirement_id"] == requirement_id
    )
    match_id = seller_match["id"]
    accepted = client.post(
        f"/api/seller-responses/matches/{match_id}",
        headers=landlord_headers,
        json={
            "decision": "accepted",
            "approved_fields": ["full_address", "viewing_instructions"],
        },
    )
    assert accepted.status_code == 200, accepted.text
    assert accepted.json()["disclosure"]["is_disclosed"] is True

    invalid_clarification = client.post(
        f"/api/requirements/{requirement_id}/clarify",
        headers=buyer_headers,
        json={"additional_details": "Please update my preferences"},
    )
    assert invalid_clarification.status_code == 200, invalid_clarification.text
    assert invalid_clarification.json()["status"] == "needs_clarification"
    assert invalid_clarification.json()["current_revision_number"] == 2
    assert invalid_clarification.json()["matches"] == []

    with session_factory() as db:
        match = db.get(PropertyMatch, match_id)
        assert match is not None
        assert match.status == "superseded"
        assert match.disclosure is not None
        assert match.disclosure.is_disclosed is False
        assert match.disclosure.revoked_at is not None
        assert db.scalar(
            select(SellerResponse).where(SellerResponse.match_id == match_id)
        ) is not None
        assert db.scalar(
            select(DisclosureRecord).where(DisclosureRecord.match_id == match_id)
        ) is not None
        assert any(
            row.action == "match_accepted_disclosure_enabled"
            and row.resource_id == str(match_id)
            for row in db.scalars(select(AuditLog)).all()
        )

    assert all(
        item["id"] != match_id
        for item in client.get("/api/matches", headers=buyer_headers).json()
    )
    assert all(
        item["id"] != match_id
        for item in client.get("/api/matches/seller-inbox", headers=landlord_headers).json()
    )
    historical_decision = client.post(
        f"/api/seller-responses/matches/{match_id}",
        headers=landlord_headers,
        json={"decision": "accepted"},
    )
    assert historical_decision.status_code == 409

    valid_clarification = client.post(
        f"/api/requirements/{requirement_id}/clarify",
        headers=buyer_headers,
        json={"additional_details": "I meant Whitefield"},
    )
    assert valid_clarification.status_code == 200, valid_clarification.text
    assert valid_clarification.json()["status"] == "matched"
    assert valid_clarification.json()["current_revision_number"] == 3
    revised_match = next(
        item
        for item in valid_clarification.json()["matches"]
        if item["property_id"] == seller_match["property_id"]
    )
    assert revised_match["id"] != match_id
    assert revised_match["revision_number"] == 3
    assert revised_match["status"] == "pending_seller"
    assert revised_match["disclosure"]["is_disclosed"] is False
    buyer_detail = client.get(f"/api/matches/{match_id}", headers=buyer_headers)
    assert buyer_detail.status_code == 200
    assert buyer_detail.json()["property"]["full_address"] is None
    with session_factory() as db:
        assert db.scalar(
            select(SellerResponse).where(SellerResponse.match_id == match_id)
        ) is not None
        match = db.get(PropertyMatch, match_id)
        assert match is not None and match.revision.revision_number == 1
        assert match.status == "superseded"
        assert match.disclosure is not None
        assert match.disclosure.is_disclosed is False
        assert match.disclosure.revoked_at is not None


def test_matching_engine_blocks_invalid_persisted_mandatory_fields(
    test_client, monkeypatch
):
    client, session_factory = test_client
    buyer_headers = _login(client, "buyer@placeza.demo")

    def analyze_requirement(_raw_text, explicit_mandatory=None):
        return {
            "criteria": {
                "property_category": "residential",
                "property_type": "residential_apartment",
                "transaction_type": "rent",
                "locality": "Whitefield",
                "city": "Bengaluru",
                "min_budget": None,
                "max_budget": 30000,
                "bedrooms": 2,
                "min_area_sqft": None,
                "furnishing": None,
                "preferences": [],
                "mandatory_fields": explicit_mandatory or [],
                "missing_fields": [],
                "clarification_questions": [],
            },
            "ai_summary": "Requirement for matching-engine guard test",
            "provider": "test",
            "model_name": None,
            "error_message": None,
            "latency_ms": 0,
        }

    monkeypatch.setattr(requirement_matching_agent, "analyze_requirement", analyze_requirement)
    submitted = client.post(
        "/api/requirements",
        headers=buyer_headers,
        json={
            "raw_text": "2 BHK apartment for rent in Whitefield under ₹30,000",
            "mandatory_fields": ["max_budget"],
        },
    )
    assert submitted.status_code == 201, submitted.text
    requirement_id = submitted.json()["id"]
    original_match_ids = {match["id"] for match in submitted.json()["matches"]}
    assert original_match_ids

    with session_factory() as db:
        requirement = db.get(Requirement, requirement_id)
        assert requirement is not None and requirement.criteria is not None
        requirement.criteria.mandatory_fields_json = '["buyer_email"]'
        requirement.status = "open"

        from app.services.matching_engine import run_matching_for_requirement

        assert run_matching_for_requirement(db, requirement) == []
        assert requirement.status == "needs_clarification"
        db.commit()

        stored_matches = db.scalars(
            select(PropertyMatch).where(
                PropertyMatch.requirement_id == requirement_id
            )
        ).all()
        assert {match.id for match in stored_matches} == original_match_ids
        assert all(match.status == "superseded" for match in stored_matches)

    result = client.get(
        f"/api/requirements/{requirement_id}",
        headers=buyer_headers,
    )
    assert result.status_code == 200
    assert result.json()["status"] == "needs_clarification"
    assert result.json()["matches"] == []


def test_seller_approval_rejection_clarification_and_backend_disclosure_gate(test_client):
    client, session_factory = test_client
    tenant_headers = _login(client, "tenant@placeza.demo")
    landlord_headers = _login(client, "landlord@placeza.demo")
    seller_headers = _login(client, "seller@placeza.demo")
    buyer_headers = _login(client, "buyer@placeza.demo")

    req_resp = client.post(
        "/api/requirements",
        headers=tenant_headers,
        json={
            "raw_text": "I need a 2 BHK residential apartment for rent in Whitefield between ₹20,000 and ₹30,000."
        },
    )
    assert req_resp.status_code == 201
    matches = req_resp.json()["matches"]
    assert len(matches) >= 2
    match_exact = matches[0]
    match_other = matches[1]

    # Before approval: tenant cannot see full_address
    before = client.get(f"/api/matches/{match_exact['id']}", headers=tenant_headers)
    assert before.status_code == 200
    assert before.json()["property"]["full_address"] is None
    assert before.json()["disclosure"]["is_disclosed"] is False

    # Unauthorized seller (does not own landlord's Whitefield property) is blocked from deciding
    unauth = client.post(
        f"/api/seller-responses/matches/{match_exact['id']}",
        headers=seller_headers,
        json={"decision": "accepted"},
    )
    assert unauth.status_code == 403

    # Landlord sees customer alias only (private email/phone NOT exposed in match payload)
    inbox = client.get("/api/matches/seller-inbox", headers=landlord_headers)
    assert inbox.status_code == 200
    assert "tenant@placeza.demo" not in inbox.text
    assert "+91-98000-11002" not in inbox.text

    # 1) Clarification request MUST NOT unlock disclosure
    clarify_resp = client.post(
        f"/api/seller-responses/matches/{match_exact['id']}",
        headers=landlord_headers,
        json={
            "decision": "clarification_requested",
            "clarification_prompt": "How many people will occupy the 2 BHK?",
        },
    )
    assert clarify_resp.status_code == 200
    after_clarify = client.get(f"/api/matches/{match_exact['id']}", headers=tenant_headers)
    assert after_clarify.json()["status"] == "clarification_requested"
    assert after_clarify.json()["property"]["full_address"] is None
    assert after_clarify.json()["disclosure"]["is_disclosed"] is False

    # 2) Rejection MUST block disclosure
    reject_resp = client.post(
        f"/api/seller-responses/matches/{match_other['id']}",
        headers=landlord_headers,
        json={"decision": "rejected", "notes": "Unit already reserved."},
    )
    assert reject_resp.status_code == 200
    after_reject = client.get(f"/api/matches/{match_other['id']}", headers=tenant_headers)
    assert after_reject.json()["status"] == "rejected"
    assert after_reject.json()["property"]["full_address"] is None
    assert after_reject.json()["disclosure"]["is_disclosed"] is False

    # 3) Acceptance unlocks ONLY the approved fields for that specific tenant & property
    accept_resp = client.post(
        f"/api/seller-responses/matches/{match_exact['id']}",
        headers=landlord_headers,
        json={
            "decision": "accepted",
            "notes": "Happy to host a viewing.",
            "approved_fields": ["full_address", "viewing_instructions"],
        },
    )
    assert accept_resp.status_code == 200

    after_accept = client.get(f"/api/matches/{match_exact['id']}", headers=tenant_headers)
    prop_after = after_accept.json()["property"]
    assert prop_after["disclosure_status"] == "seller_approved"
    assert prop_after["full_address"] is not None
    assert prop_after["viewing_instructions"] is not None
    # owner_contact_note was NOT included in approved_fields, so it stays hidden!
    assert prop_after["owner_contact_note"] is None

    # Another unapproved customer (buyer) STILL cannot see restricted fields for that same property!
    other_buyer_view = client.get(f"/api/properties/{prop_after['id']}", headers=buyer_headers)
    assert other_buyer_view.status_code == 200
    assert other_buyer_view.json()["full_address"] is None

    # Audit logs recorded approval & rejection & clarification events
    with session_factory() as db:
        actions = {
            row.action
            for row in db.scalars(select(AuditLog)).all()
        }
        assert "match_clarification_requested_not_approved" in actions
        assert "match_rejected_disclosure_blocked" in actions
        assert "match_accepted_disclosure_enabled" in actions


def test_requirement_submission_and_clarification_use_coordinator_workflow(
    test_client, monkeypatch
):
    from app.agents import requirement_matching_agent
    from app.agents.coordinator import coordinator
    from app.agents.gemini_client import GeminiGenerationResult

    client, session_factory = test_client
    buyer_headers = _login(client, "buyer@placeza.demo")
    match_calls = []
    analysis_mandatory_fields = []
    original_match_requirement = coordinator.match_requirement
    original_analyze_requirement = requirement_matching_agent.analyze_requirement

    def track_analyze_requirement(raw_text, explicit_mandatory=None):
        analysis_mandatory_fields.append(explicit_mandatory)
        return original_analyze_requirement(raw_text, explicit_mandatory)

    def track_match_requirement(db, requirement):
        match_calls.append(requirement.id)
        return original_match_requirement(db, requirement)

    monkeypatch.setattr(coordinator, "match_requirement", track_match_requirement)
    monkeypatch.setattr(
        requirement_matching_agent,
        "generate_with_gemini",
        lambda *_args, **_kwargs: GeminiGenerationResult(
            ok=False,
            text=None,
            provider="deterministic_fallback",
            model_name="gemini-test",
            latency_ms=1,
            error_message="Gemini unavailable in test",
        ),
    )
    monkeypatch.setattr(
        requirement_matching_agent,
        "analyze_requirement",
        track_analyze_requirement,
    )

    submitted = client.post(
        "/api/requirements",
        headers=buyer_headers,
        json={
            "raw_text": (
                "I need a residential apartment for rent in Whitefield "
                "between ₹20,000 and ₹30,000."
            ),
            "mandatory_fields": ["bedrooms"],
        },
    )
    assert submitted.status_code == 201, submitted.text
    submitted_data = submitted.json()
    assert submitted_data["status"] == "needs_clarification"
    assert submitted_data["matches"] == []
    assert match_calls == []

    clarified = client.post(
        f"/api/requirements/{submitted_data['id']}/clarify",
        headers=buyer_headers,
        json={"additional_details": "2 BHK"},
    )
    assert clarified.status_code == 200, clarified.text
    clarified_data = clarified.json()
    assert clarified_data["status"] == "matched"
    assert clarified_data["criteria"]["bedrooms"] == 2
    assert clarified_data["matches"]
    assert "bedrooms" in analysis_mandatory_fields[0]
    assert "bedrooms" in analysis_mandatory_fields[1]
    property_ids = [match["property_id"] for match in clarified_data["matches"]]
    assert len(property_ids) == len(set(property_ids))
    match_types = [match["match_type"] for match in clarified_data["matches"]]
    assert match_types == sorted(
        match_types,
        key=lambda match_type: 0 if match_type == "exact" else 1,
    )
    assert match_calls == [submitted_data["id"]]

    valid_submission = client.post(
        "/api/requirements",
        headers=buyer_headers,
        json={
            "raw_text": (
                "I need a 2 BHK residential apartment for rent in Whitefield "
                "between ₹20,000 and ₹30,000."
            ),
            "mandatory_fields": ["bedrooms"],
        },
    )
    assert valid_submission.status_code == 201, valid_submission.text
    valid_data = valid_submission.json()
    assert valid_data["status"] == "matched"
    assert valid_data["matches"]
    assert match_calls == [submitted_data["id"], valid_data["id"]]
    assert "bedrooms" in analysis_mandatory_fields[2]

    with session_factory() as db:
        activity = db.scalars(
            select(AIActivityLog).where(
                AIActivityLog.task_type == "match_requirements"
            )
        ).all()
    assert len(activity) == 3
    assert all(row.provider == "deterministic_fallback" for row in activity)
    assert all(row.status == "fallback" for row in activity)


def test_ai_coordinator_agents_enquiries_and_document_upload(test_client):
    client, _ = test_client
    seller_headers = _login(client, "seller@placeza.demo")
    buyer_headers = _login(client, "buyer@placeza.demo")

    # AI Coordinator -> Listing Verification Agent & Price Analysis Agent & Assistant Agent
    verify = client.post(
        "/api/ai/coordinate",
        headers=seller_headers,
        json={"task_type": "verify_listing", "property_id": 4},
    )
    assert verify.status_code == 200
    assert verify.json()["agent_name"] == "Listing Verification Agent"
    assert "never prove legal ownership" in verify.json()["disclaimer"].lower()

    price = client.post(
        "/api/ai/coordinate",
        headers=buyer_headers,
        json={"task_type": "analyze_price", "property_id": 4},
    )
    assert price.status_code == 200
    assert price.json()["agent_name"] == "Price Analysis Agent"
    assert "not a certified" in price.json()["disclaimer"].lower()

    chat = client.post(
        "/api/ai/coordinate",
        headers=buyer_headers,
        json={"task_type": "assistant_chat", "message": "How does seller approval protect privacy?"},
    )
    assert chat.status_code == 200
    assert "seller" in chat.json()["result"]["answer"].lower()

    # Enquiries + Customer Management Agent
    enq = client.post(
        "/api/enquiries",
        headers=buyer_headers,
        json={
            "property_id": 4,
            "subject": "Question on parking slot",
            "message": "Is the covered car park suitable for an SUV?",
        },
    )
    assert enq.status_code == 201
    enq_id = enq.json()["id"]

    reply = client.post(
        f"/api/enquiries/{enq_id}/reply",
        headers=seller_headers,
        json={"status": "resolved", "reply_text": "Yes, two standard covered bays are allotted."},
    )
    assert reply.status_code == 200
    assert reply.json()["status"] == "resolved"

    enq_ai = client.post(
        "/api/ai/coordinate",
        headers=buyer_headers,
        json={"task_type": "summarize_enquiries"},
    )
    assert enq_ai.status_code == 200
    assert enq_ai.json()["agent_name"] == "Customer Management Agent"

    # Document upload + Document Processing Agent (safe extension & private storage)
    up = client.post(
        "/api/documents/upload",
        headers=seller_headers,
        data={"property_id": "4"},
        files={
            "file": (
                "sample_khata_note.txt",
                b"Sample Bengaluru Draft Khata Extract dated 2026-01-15 for Indiranagar Unit 501.",
                "text/plain",
            )
        },
    )
    assert up.status_code == 201
    assert "legal verification" in up.json()["disclaimer"].lower()
    assert "proof of document authenticity" in up.json()["disclaimer"].lower()

    # Invalid file extension rejected cleanly
    bad_up = client.post(
        "/api/documents/upload",
        headers=seller_headers,
        files={"file": ("malware.exe", b"MZ...", "application/octet-stream")},
    )
    assert bad_up.status_code == 400


def test_property_edit_archive_broker_rbac_and_validation_errors(test_client):
    client, _ = test_client
    seller_headers = _login(client, "seller@placeza.demo")
    broker_headers = _login(client, "broker@placeza.demo")
    buyer_headers = _login(client, "buyer@placeza.demo")
    admin_headers = _login(client, "admin@placeza.demo")

    # Invalid JWT rejected
    assert client.get("/api/auth/me", headers={"Authorization": "Bearer invalid.jwt.token"}).status_code == 401

    # Invalid broker ID rejected with 400 (not 500)
    bad_broker = client.post(
        "/api/properties",
        headers=seller_headers,
        json={
            "title": "Bad Broker Test Property",
            "description": "Testing invalid broker foreign key validation.",
            "property_category": "residential",
            "property_type": "residential_apartment",
            "transaction_type": "sale",
            "locality": "HSR Layout",
            "full_address": "Hidden 101",
            "price": 9000000,
            "area_sqft": 1200,
            "managed_by_broker_id": 99999,
        },
    )
    assert bad_broker.status_code == 400

    # Seller creates a property and edits it
    created = client.post(
        "/api/properties",
        headers=seller_headers,
        json={
            "title": "3 BHK Spacious Flat in Jayanagar",
            "description": "Residential flat near Jayanagar 4th Block shopping complex.",
            "property_category": "residential",
            "property_type": "residential_apartment",
            "transaction_type": "sale",
            "locality": "Jayanagar",
            "full_address": "Flat 12, Secret Block, Jayanagar 4th Block",
            "price": 14000000,
            "bedrooms": 3,
            "bathrooms": 3,
            "area_sqft": 1650,
        },
    )
    assert created.status_code == 201
    prop_id = created.json()["id"]

    # Unassigned broker cannot edit seller's property
    assert (
        client.put(
            f"/api/properties/{prop_id}",
            headers=broker_headers,
            json={"price": 13500000},
        ).status_code
        == 403
    )

    # Owner updates price
    updated = client.put(
        f"/api/properties/{prop_id}",
        headers=seller_headers,
        json={"price": 13500000},
    )
    assert updated.status_code == 200
    assert updated.json()["price"] == 13500000

    # Unauthorized document upload linked to another owner's property is blocked
    unauth_doc = client.post(
        "/api/documents/upload",
        headers=buyer_headers,
        data={"property_id": str(prop_id)},
        files={"file": ("note.txt", b"Test document text", "text/plain")},
    )
    assert unauth_doc.status_code == 403

    # Invalid match_id on enquiry returns clean 400
    bad_enq = client.post(
        "/api/enquiries",
        headers=buyer_headers,
        json={
            "property_id": prop_id,
            "match_id": 99999,
            "subject": "Invalid match test",
            "message": "Testing clean error handling on bad match_id.",
        },
    )
    assert bad_enq.status_code == 400

    # Admin cannot deactivate themselves
    me_admin = client.get("/api/auth/me", headers=admin_headers).json()
    self_lock = client.patch(
        f"/api/admin/users/{me_admin['id']}",
        headers=admin_headers,
        json={"is_active": False},
    )
    assert self_lock.status_code == 400

    # Owner archives property -> hidden from buyers (404), still accessible to owner
    archived = client.delete(f"/api/properties/{prop_id}", headers=seller_headers)
    assert archived.status_code == 200
    assert client.get(f"/api/properties/{prop_id}", headers=buyer_headers).status_code == 404
    assert client.get(f"/api/properties/{prop_id}", headers=seller_headers).status_code == 200


def test_multi_seller_reject_and_accept_isolation_plus_disclosure_revoke(test_client):
    client, _ = test_client
    seller_a_headers = _login(client, "seller@placeza.demo")
    buyer_headers = _login(client, "buyer@placeza.demo")

    # Register Seller B
    reg_b = client.post(
        "/api/auth/register",
        json={
            "full_name": "Kavya Murthy",
            "email": "sellerb@example.com",
            "phone": "+91-98111-22222",
            "password": "SellerBPassword!1",
            "role": "seller",
            "city": "Bengaluru",
        },
    )
    assert reg_b.status_code == 201
    seller_b_headers = {"Authorization": f"Bearer {reg_b.json()['access_token']}"}

    # Seller B publishes a competing 2 BHK sale apartment in HSR Layout
    prop_b = client.post(
        "/api/properties",
        headers=seller_b_headers,
        json={
            "title": "2 BHK Parkview Apartment in HSR Layout Sector 1",
            "description": "Ready-to-move 2 BHK residential apartment for sale in HSR Layout.",
            "property_category": "residential",
            "property_type": "residential_apartment",
            "transaction_type": "sale",
            "locality": "HSR Layout",
            "landmark": "Near Agara Lake",
            "full_address": "Unit 304, Seller B Towers, HSR Sector 1, Bengaluru 560102",
            "owner_contact_note": "Seller B Private Contact: +91-98111-22222",
            "viewing_instructions": "Call 1 hour ahead.",
            "price": 9500000,
            "bedrooms": 2,
            "bathrooms": 2,
            "area_sqft": 1220,
        },
    )
    assert prop_b.status_code == 201
    prop_b_id = prop_b.json()["id"]

    # Buyer submits requirement matching both Seller A (#5 HSR Layout ₹98L) and Seller B (HSR Layout ₹95L)
    req_resp = client.post(
        "/api/requirements",
        headers=buyer_headers,
        json={
            "raw_text": "Looking to buy a 2 BHK residential apartment for sale in HSR Layout under ₹1.05 Cr"
        },
    )
    assert req_resp.status_code == 201
    matches = req_resp.json()["matches"]
    match_a = next(m for m in matches if m["property_id"] == 5)
    match_b = next(m for m in matches if m["property_id"] == prop_b_id)

    # Seller A rejects their match
    rej = client.post(
        f"/api/seller-responses/matches/{match_a['id']}",
        headers=seller_a_headers,
        json={"decision": "rejected", "notes": "Not available this month."},
    )
    assert rej.status_code == 200

    # Seller B accepts their own match independently
    acc = client.post(
        f"/api/seller-responses/matches/{match_b['id']}",
        headers=seller_b_headers,
        json={
            "decision": "accepted",
            "approved_fields": ["full_address", "owner_contact_note"],
        },
    )
    assert acc.status_code == 200

    # Buyer sees Seller B's approved fields, while Seller A's match remains rejected & locked
    view_a = client.get(f"/api/matches/{match_a['id']}", headers=buyer_headers).json()
    view_b = client.get(f"/api/matches/{match_b['id']}", headers=buyer_headers).json()
    assert view_a["status"] == "rejected"
    assert view_a["property"]["full_address"] is None
    assert view_b["status"] == "accepted"
    assert view_b["property"]["full_address"] == "Unit 304, Seller B Towers, HSR Sector 1, Bengaluru 560102"
    assert view_b["property"]["owner_contact_note"] is not None
    assert view_b["property"]["viewing_instructions"] is None  # not in approved_fields

    # Seller B revokes disclosure -> buyer loses access immediately
    rev = client.post(f"/api/disclosures/match/{match_b['id']}/revoke", headers=seller_b_headers)
    assert rev.status_code == 200
    assert rev.json()["is_disclosed"] is False
    after_rev = client.get(f"/api/matches/{match_b['id']}", headers=buyer_headers).json()
    assert after_rev["property"]["full_address"] is None


def test_all_six_agents_and_duplicate_detection(test_client):
    client, _ = test_client
    seller_headers = _login(client, "seller@placeza.demo")

    # Create a duplicate of sample listing #5 (HSR Layout, sale, 1240 sqft, ₹98L)
    dup = client.post(
        "/api/properties",
        headers=seller_headers,
        json={
            "title": "Duplicate Test 2 BHK in HSR Layout",
            "description": "Short text",
            "property_category": "residential",
            "property_type": "residential_apartment",
            "transaction_type": "sale",
            "locality": "HSR Layout",
            "full_address": "Dup Addr",
            "price": 9800000,
            "bedrooms": 2,
            "bathrooms": 2,
            "area_sqft": 1240,
        },
    )
    assert dup.status_code == 201
    dup_id = dup.json()["id"]

    # Agent 1 via coordinator
    r1 = client.post(
        "/api/ai/coordinate",
        headers=seller_headers,
        json={"task_type": "match_requirements", "message": "2 BHK apartment for rent in Whitefield 25k"},
    )
    assert r1.status_code == 200
    assert r1.json()["agent_name"] == "Property Requirement Matching Agent"
    assert r1.json()["provider"] == "deterministic_fallback"

    # Agent 2 duplicate & missing field detection
    r2 = client.post(
        "/api/ai/coordinate",
        headers=seller_headers,
        json={"task_type": "verify_listing", "property_id": dup_id},
    )
    assert r2.status_code == 200
    warnings_joined = " ".join(r2.json()["result"]["warnings"]).lower()
    assert "duplicate" in warnings_joined
    assert "landmark" in r2.json()["result"]["missing_fields"]

    # Agent 4 via uploaded document + coordinator summarize_document
    up = client.post(
        "/api/documents/upload",
        headers=seller_headers,
        files={"file": ("lease_draft.txt", b"Bengaluru Rental Agreement dated 2026-04-01 for Whitefield flat.", "text/plain")},
    )
    assert up.status_code == 201
    doc_id = up.json()["id"]
    r4 = client.post(
        "/api/ai/coordinate",
        headers=seller_headers,
        json={"task_type": "summarize_document", "document_id": doc_id},
    )
    assert r4.status_code == 200
    assert r4.json()["agent_name"] == "Document Processing Agent"


def test_gemini_mode_and_error_fallback_handling(test_client, monkeypatch):
    from app.agents import assistant_agent
    from app.agents.gemini_client import GeminiGenerationResult

    client, _ = test_client
    buyer_headers = _login(client, "buyer@placeza.demo")

    # 1. Simulate successful Gemini SDK response
    monkeypatch.setattr(
        assistant_agent,
        "generate_with_gemini",
        lambda *_args, **_kwargs: GeminiGenerationResult(
            ok=True,
            text="Bengaluru residential rentals in Whitefield depend on metro proximity.",
            provider="gemini",
            model_name="gemini-2.5-flash",
            latency_ms=35,
            error_message=None,
        ),
    )
    ok_resp = client.post(
        "/api/ai/coordinate",
        headers=buyer_headers,
        json={"task_type": "assistant_chat", "message": "Tell me about Whitefield rentals"},
    )
    assert ok_resp.status_code == 200
    assert ok_resp.json()["provider"] == "gemini"
    assert ok_resp.json()["status"] == "success"
    assert "Whitefield" in ok_resp.json()["result"]["answer"]

    # 2. Simulate Gemini quota/network error -> honest fallback reporting
    monkeypatch.setattr(
        assistant_agent,
        "generate_with_gemini",
        lambda *_args, **_kwargs: GeminiGenerationResult(
            ok=False,
            text=None,
            provider="deterministic_fallback",
            model_name="gemini-2.5-flash",
            latency_ms=12,
            error_message="Quota exceeded (429)",
        ),
    )
    fb_resp = client.post(
        "/api/ai/coordinate",
        headers=buyer_headers,
        json={"task_type": "assistant_chat", "message": "How does seller approval work?"},
    )
    assert fb_resp.status_code == 200
    assert fb_resp.json()["provider"] == "deterministic_fallback"
    assert fb_resp.json()["status"] == "fallback"
    assert fb_resp.json()["error_message"] == "Quota exceeded (429)"
    assert "seller" in fb_resp.json()["result"]["answer"].lower()


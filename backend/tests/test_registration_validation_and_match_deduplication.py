import json

import pytest
from pydantic import ValidationError

from app.schemas.auth import RegisterRequest


@pytest.mark.parametrize(
    "name",
    ["Arun Kumar", "Mary Jane", "Anne-Marie", "O'Connor", "D'Arcy-Smith"],
)
def test_valid_registration_names(name):
    payload = RegisterRequest(
        full_name=name,
        email="valid@example.com",
        phone="9876543210",
        password="StrongPassword!123",
    )
    assert payload.full_name == " ".join(name.strip().split())


@pytest.mark.parametrize("name", ["Arun123", "12345", "@@@", "   ", "Arun_ Kumar"])
def test_invalid_registration_names(name):
    with pytest.raises(ValidationError):
        RegisterRequest(
            full_name=name,
            email="valid@example.com",
            phone="9876543210",
            password="StrongPassword!123",
        )


@pytest.mark.parametrize(
    ("phone", "normalized"),
    [
        ("9876543210", "9876543210"),
        ("8765432109", "8765432109"),
        ("7654321098", "7654321098"),
        ("6543210987", "6543210987"),
        ("+91-9876543210", "9876543210"),
        ("91-9876543210", "9876543210"),
        ("919876543210", "9876543210"),
    ],
)
def test_valid_indian_mobile_normalization(phone, normalized):
    payload = RegisterRequest(
        full_name="Arun Kumar",
        email="phone@example.com",
        phone=phone,
        password="StrongPassword!123",
    )
    assert payload.phone == normalized


@pytest.mark.parametrize(
    "phone",
    ["1234567457", "0123456789", "987654321", "98765432101", "987654321a", "+1-9876543210"],
)
def test_invalid_indian_mobile_numbers(phone):
    with pytest.raises(ValidationError):
        RegisterRequest(
            full_name="Arun Kumar",
            email="phone-invalid@example.com",
            phone=phone,
            password="StrongPassword!123",
        )


def test_registration_api_validation(test_client):
    client, _ = test_client
    bad_name = client.post(
        "/api/auth/register",
        json={
            "full_name": "Arun123",
            "email": "bad-name@example.com",
            "phone": "9876543210",
            "password": "StrongPassword!123",
            "role": "buyer",
        },
    )
    assert bad_name.status_code == 422
    assert "Name" in bad_name.text

    bad_phone = client.post(
        "/api/auth/register",
        json={
            "full_name": "Arun Kumar",
            "email": "bad-phone@example.com",
            "phone": "1234567457",
            "password": "StrongPassword!123",
            "role": "buyer",
        },
    )
    assert bad_phone.status_code == 422
    assert "mobile" in bad_phone.text.lower()


def test_property_search_and_aggregated_matches_are_unique(test_client):
    client, _ = test_client
    from app.db.init_db import DEMO_PASSWORD

    login = client.post(
        "/api/auth/login",
        json={"email": "buyer@placeza.demo", "password": DEMO_PASSWORD},
    )
    assert login.status_code == 200, login.text
    headers = {"Authorization": f"Bearer {login.json()['access_token']}"}

    search = client.get("/api/search", params={"property_type": "villa"})
    assert search.status_code == 200
    ids = [item["id"] for item in search.json()]
    assert len(ids) == len(set(ids))

    for raw_text in (
        "I want to buy a villa in Hebbal",
        "Find a residential villa for sale in Hebbal",
    ):
        submitted = client.post(
            "/api/requirements",
            headers=headers,
            json={"raw_text": raw_text, "mandatory_fields": ["property_type", "locality"]},
        )
        assert submitted.status_code in (201, 200), submitted.text

    matches = client.get("/api/matches", headers=headers)
    assert matches.status_code == 200
    match_property_ids = [item["property_id"] for item in matches.json()]
    assert len(match_property_ids) == len(set(match_property_ids))

    types = [item["match_type"] for item in matches.json()]
    assert types == sorted(types, key=lambda value: 0 if value == "exact" else 1)


def test_villa_requirements_never_recommend_other_property_types(test_client):
    client, _ = test_client
    from app.db.init_db import DEMO_PASSWORD

    login = client.post(
        "/api/auth/login",
        json={"email": "buyer@placeza.demo", "password": DEMO_PASSWORD},
    )
    headers = {"Authorization": f"Bearer {login.json()['access_token']}"}

    submitted = client.post(
        "/api/requirements",
        headers=headers,
        json={
            "raw_text": "I want to buy a villa in Hebbal, Bengaluru under ₹5 Cr",
            "mandatory_fields": ["property_type", "locality", "max_budget"],
        },
    )
    assert submitted.status_code == 201, submitted.text
    for match in submitted.json()["matches"]:
        assert match["property"]["property_type"] == "villa"


def _matching_objects(**overrides):
    from types import SimpleNamespace

    prop_values = {
        "id": 999,
        "city": "Bengaluru",
        "transaction_type": "sale",
        "property_category": "residential",
        "property_type": "villa",
        "locality": "Yelahanka",
        "bedrooms": 4,
        "price": 15000000,
        "furnishing": "semi_furnished",
        "area_sqft": 2400,
        "amenities_json": '["Garden", "Parking"]',
    }
    criteria_values = {
        "city": "Bengaluru",
        "transaction_type": "sale",
        "property_category": "residential",
        "property_type": "villa",
        "locality": "Hebbal",
        "bedrooms": 4,
        "min_budget": None,
        "max_budget": 10000000,
        "furnishing": None,
        "min_area_sqft": None,
        "mandatory_fields_json": "[]",
        "preferences_json": "[]",
    }
    prop_values.update(overrides.get("property", {}))
    criteria_values.update(overrides.get("criteria", {}))
    return SimpleNamespace(**prop_values), SimpleNamespace(**criteria_values)


def test_optional_budget_overage_is_ranked_as_close_instead_of_discarded():
    from app.services.matching_engine import evaluate_property_against_criteria

    prop, criteria = _matching_objects()
    candidate = evaluate_property_against_criteria(prop, criteria)
    assert candidate is not None
    assert candidate.match_type == "close"
    assert any("Over budget" in item for item in candidate.mismatched_criteria)


def test_mandatory_budget_is_never_relaxed_for_closest_matches():
    from app.services.matching_engine import evaluate_property_against_criteria

    prop, criteria = _matching_objects(criteria={"mandatory_fields_json": '["max_budget"]'})
    assert evaluate_property_against_criteria(prop, criteria) is None


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("locality", None),
        ("min_budget", None),
        ("max_budget", None),
        ("bedrooms", None),
        ("bedrooms", 0),
        ("min_area_sqft", 1_000_001),
        ("property_type", "unsupported_type"),
        ("furnishing", "unsupported_furnishing"),
    ],
)
def test_engine_fails_closed_for_missing_or_invalid_mandatory_values(field, value):
    from app.services.matching_engine import evaluate_property_against_criteria

    prop, criteria = _matching_objects(
        criteria={
            field: value,
            "mandatory_fields_json": f'["{field}"]',
        }
    )
    assert evaluate_property_against_criteria(prop, criteria) is None


@pytest.mark.parametrize(
    "mandatory_fields_json",
    [
        '["buyer_email"]',
        '["locality", "unexpected_filter"]',
        "{malformed json",
    ],
)
def test_engine_rejects_unsupported_or_malformed_mandatory_field_lists(
    mandatory_fields_json,
):
    from app.services.matching_engine import evaluate_property_against_criteria

    prop, criteria = _matching_objects(
        criteria={"mandatory_fields_json": mandatory_fields_json}
    )
    assert evaluate_property_against_criteria(prop, criteria) is None


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("property_category", None),
        ("transaction_type", None),
    ],
)
def test_engine_always_requires_category_and_transaction_type(field, value):
    from app.services.matching_engine import evaluate_property_against_criteria

    prop, criteria = _matching_objects(
        criteria={
            field: value,
            "mandatory_fields_json": "[]",
        }
    )
    assert evaluate_property_against_criteria(prop, criteria) is None


@pytest.mark.parametrize(
    ("field", "property_overrides", "criteria_overrides"),
    [
        (
            "min_budget",
            {"price": 15_000_000},
            {"min_budget": 16_000_000, "max_budget": 20_000_000},
        ),
        (
            "max_budget",
            {"price": 15_000_000},
            {"max_budget": 10_000_000},
        ),
        (
            "bedrooms",
            {"bedrooms": 4},
            {"bedrooms": 3},
        ),
        (
            "min_area_sqft",
            {"area_sqft": 2_400},
            {"min_area_sqft": 2_500},
        ),
        (
            "furnishing",
            {"furnishing": "semi_furnished"},
            {"furnishing": "furnished"},
        ),
    ],
)
def test_mandatory_criteria_are_hard_constraints(
    field, property_overrides, criteria_overrides
):
    from app.services.matching_engine import evaluate_property_against_criteria

    prop, criteria = _matching_objects(
        property=property_overrides,
        criteria={
            **criteria_overrides,
            "mandatory_fields_json": f'["{field}"]',
        },
    )
    assert evaluate_property_against_criteria(prop, criteria) is None


def test_mandatory_locality_uses_normalized_equality_not_substring():
    from app.services.matching_engine import evaluate_property_against_criteria

    prop, criteria = _matching_objects(
        property={"locality": "Hebbal Extension"},
        criteria={"mandatory_fields_json": '["locality"]'},
    )
    assert evaluate_property_against_criteria(prop, criteria) is None


def test_mandatory_locality_accepts_case_spacing_and_known_aliases():
    from app.services.matching_engine import evaluate_property_against_criteria

    prop, criteria = _matching_objects(
        property={"locality": "Brookefield", "price": 10_000_000},
        criteria={
            "locality": "  BROOK   FIELD ",
            "mandatory_fields_json": '["locality"]',
        },
    )
    candidate = evaluate_property_against_criteria(prop, criteria)
    assert candidate is not None
    assert candidate.match_type == "exact"


def test_close_match_cannot_violate_any_recognized_mandatory_constraint():
    from app.services.matching_engine import evaluate_property_against_criteria

    prop, criteria = _matching_objects(
        property={
            "locality": "Hebbal",
            "price": 15_000_000,
            "bedrooms": 4,
            "area_sqft": 2_400,
            "furnishing": "semi_furnished",
        },
        criteria={
            "locality": "Hebbal",
            "min_budget": 10_000_000,
            "max_budget": 20_000_000,
            "bedrooms": 4,
            "min_area_sqft": 2_000,
            "furnishing": "semi_furnished",
            "mandatory_fields_json": (
                '["locality", "min_budget", "max_budget", "bedrooms", '
                '"min_area_sqft", "furnishing"]'
            ),
            "preferences_json": '["pool"]',
        },
    )
    candidate = evaluate_property_against_criteria(prop, criteria)
    assert candidate is not None
    assert candidate.match_type == "close"


def test_nearby_locality_is_ranked_and_explained():
    from app.services.matching_engine import evaluate_property_against_criteria

    prop, criteria = _matching_objects()
    candidate = evaluate_property_against_criteria(prop, criteria)
    assert candidate is not None
    assert any("Nearby locality" in item for item in candidate.mismatched_criteria)


def test_city_is_an_eligibility_constraint():
    from app.services.matching_engine import evaluate_property_against_criteria

    prop, criteria = _matching_objects(property={"city": "Chennai"})
    assert evaluate_property_against_criteria(prop, criteria) is None


def test_requested_villa_type_is_never_relaxed():
    from app.services.matching_engine import evaluate_property_against_criteria

    prop, criteria = _matching_objects(property={"property_type": "residential_apartment"})
    assert evaluate_property_against_criteria(prop, criteria) is None


@pytest.mark.parametrize(
    ("text", "expected_type"),
    [
        ("I need an industrial workspace for rent in Whitefield", "commercial_industrial"),
        (
            "I need an office or industrial workspace for rent in Whitefield",
            "commercial_office_or_industrial",
        ),
    ],
)
def test_deterministic_extraction_distinguishes_commercial_workspace_types(
    text, expected_type
):
    from app.agents.requirement_matching_agent import _deterministic_extract

    assert _deterministic_extract(text)["property_type"] == expected_type


@pytest.mark.parametrize(
    ("text", "gemini_type", "expected_type"),
    [
        (
            "I need an industrial workspace for rent in Whitefield",
            "commercial_office",
            "commercial_industrial",
        ),
        (
            "I need an office workspace for rent in Whitefield",
            "commercial_industrial",
            "commercial_office",
        ),
    ],
)
def test_gemini_cannot_cross_classify_commercial_workspace(
    monkeypatch, text, gemini_type, expected_type
):
    from types import SimpleNamespace

    from app.agents import requirement_matching_agent

    monkeypatch.setattr(
        requirement_matching_agent,
        "generate_with_gemini",
        lambda *_args, **_kwargs: SimpleNamespace(
            ok=True,
            text=json.dumps(
                {
                    "property_category": "commercial",
                    "property_type": gemini_type,
                }
            ),
            provider="test",
            model_name="test",
            latency_ms=0,
            error_message=None,
        ),
    )

    result = requirement_matching_agent.analyze_requirement(text)
    assert result["criteria"]["property_type"] == expected_type


@pytest.mark.parametrize(
    ("requested_type", "property_type", "should_match"),
    [
        ("commercial_office", "commercial_industrial", False),
        ("commercial_industrial", "commercial_office", False),
        ("commercial_office_or_industrial", "commercial_office", True),
        ("commercial_office_or_industrial", "commercial_industrial", True),
        ("commercial_office_or_industrial", "commercial_retail", False),
    ],
)
def test_commercial_workspace_type_constraints(
    requested_type, property_type, should_match
):
    from app.services.matching_engine import evaluate_property_against_criteria

    prop, criteria = _matching_objects(
        property={
            "property_category": "commercial",
            "property_type": property_type,
        },
        criteria={
            "property_category": "commercial",
            "property_type": requested_type,
            "mandatory_fields_json": '["property_type"]',
        },
    )
    assert (evaluate_property_against_criteria(prop, criteria) is not None) is should_match


def test_multiple_mandatory_localities_match_any_selected_locality():
    from app.services.matching_engine import evaluate_property_against_criteria

    prop, criteria = _matching_objects(
        property={"locality": "Hebbal", "price": 10_000_000},
        criteria={
            "locality": "Whitefield",
            "preferred_localities_json": '["Whitefield", "Hebbal"]',
            "mandatory_fields_json": '["locality"]',
        },
    )
    candidate = evaluate_property_against_criteria(prop, criteria)
    assert candidate is not None
    assert candidate.match_type == "exact"
    assert any("Locality: Hebbal" in item for item in candidate.matched_criteria)


def test_mandatory_multiple_localities_reject_properties_outside_the_selection():
    from app.services.matching_engine import evaluate_property_against_criteria

    prop, criteria = _matching_objects(
        property={"locality": "Indiranagar"},
        criteria={
            "locality": "Whitefield",
            "preferred_localities_json": '["Whitefield", "Hebbal"]',
            "mandatory_fields_json": '["locality"]',
        },
    )
    assert evaluate_property_against_criteria(prop, criteria) is None


def test_optional_multiple_localities_use_only_known_existing_adjacencies():
    from app.services.matching_engine import evaluate_property_against_criteria

    prop, criteria = _matching_objects(
        property={"locality": "Peenya"},
        criteria={
            "preferred_localities_json": '["Whitefield", "Hebbal"]',
            "mandatory_fields_json": "[]",
        },
    )
    candidate = evaluate_property_against_criteria(prop, criteria)
    assert candidate is not None
    assert candidate.match_type == "close"
    assert any(
        "precise distance unavailable" in item
        for item in candidate.mismatched_criteria
    )
    assert not any("Nearby locality" in item for item in candidate.mismatched_criteria)


def test_multiple_locality_aliases_are_normalized_and_deduplicated():
    from app.services.matching_engine import evaluate_property_against_criteria

    prop, criteria = _matching_objects(
        property={"locality": "Brookefield", "price": 10_000_000},
        criteria={
            "locality": "Brookfield",
            "preferred_localities_json": '["Brookfield", "Brookefield"]',
            "mandatory_fields_json": '["locality"]',
        },
    )
    candidate = evaluate_property_against_criteria(prop, criteria)
    assert candidate is not None
    assert candidate.match_type == "exact"


def test_unsupported_optional_preferred_locality_fails_closed():
    from app.services.matching_engine import evaluate_property_against_criteria

    prop, criteria = _matching_objects(
        criteria={"preferred_localities_json": '["Unsupportedville"]'}
    )
    assert evaluate_property_against_criteria(prop, criteria) is None

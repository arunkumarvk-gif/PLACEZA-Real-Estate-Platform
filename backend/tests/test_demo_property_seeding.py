import json

import pytest
from sqlalchemy import create_engine, event, select
from sqlalchemy.orm import Session, sessionmaker

from app.db.database import Base
from app.db.init_db import (
    SAMPLE_USERS,
    _build_sample_properties,
    init_db,
)
from app.db.models import DemoPropertySeed, Property, PropertyImage, User
from app.services.disclosure import serialize_property_for_user


@pytest.fixture()
def isolated_session(tmp_path):
    engine = create_engine(
        f"sqlite:///{(tmp_path / 'seed_test.db').as_posix()}",
        connect_args={"check_same_thread": False},
        future=True,
    )

    @event.listens_for(engine, "connect")
    def enable_foreign_keys(connection, _record):
        cursor = connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    Base.metadata.create_all(bind=engine)
    test_session = sessionmaker(bind=engine, expire_on_commit=False)()
    try:
        yield test_session
    finally:
        test_session.close()
        engine.dispose()


def test_fresh_database_seeds_twenty_properties_and_all_images(isolated_session):
    init_db(db=isolated_session)

    properties = isolated_session.scalars(select(Property)).all()
    seed_rows = isolated_session.scalars(select(DemoPropertySeed)).all()
    images = isolated_session.scalars(select(PropertyImage)).all()

    assert len(properties) == 20
    assert len(seed_rows) == 20
    assert len(images) == 60
    assert all(prop.is_sample_data for prop in properties)
    assert all(prop.verification_status == "unverified_sample" for prop in properties)

    expected_inventory = {
        "property-09": ("Jayanagar", "residential", "rent", 28000, 2),
        "property-10": ("Sarjapur Road", "residential", "rent", 42000, 3),
        "property-11": ("Electronic City", "residential", "rent", 16000, 1),
        "property-12": ("Marathahalli", "residential", "sale", 8500000, 2),
        "property-13": ("Rajajinagar", "residential", "sale", 14500000, 3),
        "property-14": ("Yelahanka", "residential", "sale", 21000000, 4),
        "property-15": ("Bellandur", "commercial", "rent", 95000, None),
        "property-16": ("Banashankari", "commercial", "rent", 55000, None),
        "property-17": ("Peenya", "commercial", "rent", 120000, None),
        "property-18": ("BTM Layout", "commercial", "sale", 11000000, None),
        "property-19": ("Whitefield", "commercial", "sale", 17500000, None),
        "property-20": ("JP Nagar", "commercial", "sale", 24000000, None),
    }
    for seed_key, expected in expected_inventory.items():
        prop = isolated_session.get(
            Property,
            isolated_session.get(DemoPropertySeed, seed_key).property_id,
        )
        assert (
            prop.locality,
            prop.property_category,
            prop.transaction_type,
            prop.price,
            prop.bedrooms,
        ) == expected

    for seed in seed_rows:
        property_images = [
            image for image in images if image.property_id == seed.property_id
        ]
        assert len(property_images) == 3
        assert {
            image.image_url.rsplit("/", 1)[-1] for image in property_images
        } == {"exterior.jpg", "interior.jpg", "gallery.jpg"}
        primary_images = [image for image in property_images if image.is_primary]
        assert len(primary_images) == 1
        assert primary_images[0].image_url.endswith(
            f"/{seed.seed_key}/exterior.jpg"
        )
        assert all("AI-generated illustrative" in image.caption for image in property_images)

    mapped_property = isolated_session.get(
        Property,
        isolated_session.get(DemoPropertySeed, "property-20").property_id,
    )
    serialized = serialize_property_for_user(isolated_session, mapped_property, None)
    assert serialized.is_sample_data is True
    assert "AI-generated illustrations" in serialized.sample_notice
    assert len(serialized.images) == 3
    assert next(image for image in serialized.images if image.is_primary).image_url.endswith(
        "/property-20/exterior.jpg"
    )

    init_db(db=isolated_session)
    assert isolated_session.query(Property).count() == 20
    assert isolated_session.query(DemoPropertySeed).count() == 20
    assert isolated_session.query(PropertyImage).count() == 60


def test_populated_database_adds_twelve_and_preserves_existing_rows(isolated_session):
    existing_owner = User(
        full_name="Existing User",
        email="existing@example.test",
        phone=None,
        password_hash="existing-password-hash",
        role="buyer",
        city="Bengaluru",
        is_active=True,
        token_version=7,
    )
    isolated_session.add(existing_owner)
    demo_accounts = {}
    for user_data in SAMPLE_USERS:
        if user_data["role"] not in {"seller", "landlord", "broker"}:
            continue
        user = User(
            full_name=user_data["full_name"],
            email=user_data["email"],
            phone=user_data["phone"],
            password_hash=f"unchanged-{user_data['role']}-hash",
            role=user_data["role"],
            city="Bengaluru",
            is_active=True,
            token_version=3,
        )
        isolated_session.add(user)
        demo_accounts[user.role] = user
    isolated_session.flush()

    user_listing = Property(
        owner_id=existing_owner.id,
        title="Existing user-created listing",
        description="Must remain unchanged.",
        property_category="residential",
        property_type="residential_apartment",
        transaction_type="sale",
        locality="Test Locality",
        city="Bengaluru",
        full_address="Private test address",
        price=5000000,
        bedrooms=2,
        bathrooms=1,
        area_sqft=900,
        amenities_json="[]",
        listing_status="active",
        verification_status="pending_review",
        is_sample_data=False,
    )
    isolated_session.add(user_listing)
    isolated_session.flush()
    user_image = PropertyImage(
        property_id=user_listing.id,
        image_url="/uploads/user-created.jpg",
        caption="User upload",
        is_primary=True,
        is_restricted=False,
    )
    isolated_session.add(user_image)

    legacy_definitions = _build_sample_properties(
        seller_id=demo_accounts["seller"].id,
        landlord_id=demo_accounts["landlord"].id,
        broker_id=demo_accounts["broker"].id,
    )[:8]
    legacy_properties = []
    for index, definition in enumerate(legacy_definitions, start=1):
        fields = {
            key: value
            for key, value in definition.items()
            if key not in {"seed_key", "amenities"}
        }
        prop = Property(
            **fields,
            city="Bengaluru",
            amenities_json=json.dumps(definition["amenities"]),
            listing_status="active",
            verification_status="unverified_sample",
            is_sample_data=True,
        )
        isolated_session.add(prop)
        isolated_session.flush()
        legacy_properties.append(prop)
        isolated_session.add(
            PropertyImage(
                property_id=prop.id,
                image_url=f"https://placehold.co/sample-{index}",
                caption=f"Sample placeholder preview for {prop.locality} listing",
                is_primary=True,
                is_restricted=False,
            )
        )
    isolated_session.commit()

    initial_count = isolated_session.query(Property).count()
    assert isolated_session.query(Property).filter_by(is_sample_data=True).count() == 8
    existing_user_snapshot = (
        existing_owner.email,
        existing_owner.password_hash,
        existing_owner.role,
        existing_owner.token_version,
        existing_owner.is_active,
    )
    demo_user_snapshots = {
        user.email: (user.password_hash, user.role, user.token_version)
        for user in demo_accounts.values()
    }
    user_listing_snapshot = (
        user_listing.title,
        user_listing.description,
        user_listing.owner_id,
        user_listing.price,
        user_listing.is_sample_data,
        user_image.image_url,
        user_image.caption,
        user_image.is_primary,
    )
    legacy_ids = {prop.id for prop in legacy_properties}

    init_db(db=isolated_session)

    assert isolated_session.query(Property).count() == initial_count + 12
    assert isolated_session.query(Property).filter_by(is_sample_data=True).count() == 20
    assert isolated_session.query(DemoPropertySeed).count() == 20
    assert {
        isolated_session.get(DemoPropertySeed, f"property-{index:02d}").property_id
        for index in range(1, 9)
    } == legacy_ids
    assert (
        existing_owner.email,
        existing_owner.password_hash,
        existing_owner.role,
        existing_owner.token_version,
        existing_owner.is_active,
    ) == existing_user_snapshot
    assert {
        user.email: (user.password_hash, user.role, user.token_version)
        for user in demo_accounts.values()
    } == demo_user_snapshots
    assert (
        user_listing.title,
        user_listing.description,
        user_listing.owner_id,
        user_listing.price,
        user_listing.is_sample_data,
        user_image.image_url,
        user_image.caption,
        user_image.is_primary,
    ) == user_listing_snapshot

    init_db(db=isolated_session)
    assert isolated_session.query(Property).count() == initial_count + 12
    assert isolated_session.query(Property).filter_by(is_sample_data=True).count() == 20
    assert isolated_session.query(DemoPropertySeed).count() == 20
    assert isolated_session.query(PropertyImage).filter_by(
        property_id=user_listing.id
    ).count() == 1

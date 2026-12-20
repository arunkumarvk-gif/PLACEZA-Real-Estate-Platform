"""Safe database schema creation and fictional Bengaluru sample data seeding."""

import json
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.security import hash_password
from app.db.database import Base, SessionLocal, engine
from app.db.models import DemoPropertySeed, Property, PropertyImage, User

DEMO_PASSWORD = settings.demo_user_password

SAMPLE_USERS = [
    {
        "full_name": "Aarav Nair (Demo Buyer)",
        "email": "buyer@placeza.demo",
        "phone": "+91-98000-11001",
        "role": "buyer",
    },
    {
        "full_name": "Meera Kulkarni (Demo Tenant)",
        "email": "tenant@placeza.demo",
        "phone": "+91-98000-11002",
        "role": "tenant",
    },
    {
        "full_name": "Rohan Deshmukh (Demo Seller)",
        "email": "seller@placeza.demo",
        "phone": "+91-98000-11003",
        "role": "seller",
    },
    {
        "full_name": "Priya Menon (Demo Landlord)",
        "email": "landlord@placeza.demo",
        "phone": "+91-98000-11004",
        "role": "landlord",
    },
    {
        "full_name": "Vikram Shetty (Demo Broker)",
        "email": "broker@placeza.demo",
        "phone": "+91-98000-11005",
        "role": "broker",
    },
    {
        "full_name": "Ananya Rao (Demo Admin)",
        "email": "admin@placeza.demo",
        "phone": "+91-98000-11006",
        "role": "admin",
    },
]


def _build_sample_properties(
    seller_id: int, landlord_id: int, broker_id: int
) -> list[dict]:
    """Return fictional Bengaluru demonstration listings (clearly flagged as sample data)."""
    return [
        {
            "seed_key": "property-01",
            "owner_id": landlord_id,
            "managed_by_broker_id": broker_id,
            "title": "[SAMPLE] 2 BHK Modern Apartment near ITPL Gate, Whitefield",
            "description": (
                "Fictional sample Bengaluru listing for academic demonstration. "
                "Well-ventilated 2 BHK apartment in Whitefield with covered parking, "
                "power backup, and quick access to Whitefield Metro and ITPL."
            ),
            "property_category": "residential",
            "property_type": "residential_apartment",
            "transaction_type": "rent",
            "locality": "Whitefield",
            "landmark": "Near ITPL Main Road & Pattandur Agrahara Metro",
            "full_address": "Tower B, Flat 402, Sample Residency, Pattandur Agrahara, Whitefield, Bengaluru 560066",
            "owner_contact_note": "Demo Landlord Contact: Call only after match approval (sample: +91-98000-11004)",
            "viewing_instructions": "Weekdays 5:30 PM - 7:30 PM or Saturday mornings by approved slot.",
            "price": 26000,
            "security_deposit": 100000,
            "bedrooms": 2,
            "bathrooms": 2,
            "area_sqft": 1180,
            "furnishing": "semi_furnished",
            "amenities": ["Covered Parking", "Power Backup", "24x7 Security", "Lift", "Gym"],
        },
        {
            "seed_key": "property-02",
            "owner_id": landlord_id,
            "managed_by_broker_id": None,
            "title": "[SAMPLE] 2 BHK Sunlit Flat in Whitefield Main Corridor",
            "description": (
                "Fictional sample Bengaluru listing for academic demonstration. "
                "Close-match rent option slightly above ₹30k with clubhouse and balcony."
            ),
            "property_category": "residential",
            "property_type": "residential_apartment",
            "transaction_type": "rent",
            "locality": "Whitefield",
            "landmark": "Near Hope Farm Junction, Whitefield",
            "full_address": "Block C, Unit 708, Sample Meadows, Hope Farm, Whitefield, Bengaluru 560066",
            "owner_contact_note": "Demo Landlord Contact: +91-98000-11004 (masked until approval)",
            "viewing_instructions": "Prior 24-hour appointment required.",
            "price": 32500,
            "security_deposit": 150000,
            "bedrooms": 2,
            "bathrooms": 2,
            "area_sqft": 1290,
            "furnishing": "furnished",
            "amenities": ["Clubhouse", "Swimming Pool", "Covered Parking", "Power Backup"],
        },
        {
            "seed_key": "property-03",
            "owner_id": landlord_id,
            "managed_by_broker_id": broker_id,
            "title": "[SAMPLE] 2 BHK Cozy Apartment in Brookefield (Adjacent to Whitefield)",
            "description": (
                "Fictional sample Bengaluru listing for academic demonstration. "
                "Located in Brookefield within commuting distance of Whitefield tech parks."
            ),
            "property_category": "residential",
            "property_type": "residential_apartment",
            "transaction_type": "rent",
            "locality": "Brookefield",
            "landmark": "Near Kundalahalli Gate, Brookefield",
            "full_address": "Apt 204, Sample Palms, AECS Layout, Brookefield, Bengaluru 560037",
            "owner_contact_note": "Managed with Demo Broker (+91-98000-11005) upon approval.",
            "viewing_instructions": "Daily 10 AM - 6 PM via approved visit pass.",
            "price": 24500,
            "security_deposit": 90000,
            "bedrooms": 2,
            "bathrooms": 2,
            "area_sqft": 1100,
            "furnishing": "semi_furnished",
            "amenities": ["Lift", "Security", "Two-Wheeler Parking", "Balcony"],
        },
        {
            "seed_key": "property-04",
            "owner_id": seller_id,
            "managed_by_broker_id": broker_id,
            "title": "[SAMPLE] 3 BHK Corner Residence in Indiranagar 100ft Corridor",
            "description": (
                "Fictional sample Bengaluru listing for academic demonstration. "
                "Spacious residential apartment for sale near Indiranagar Metro."
            ),
            "property_category": "residential",
            "property_type": "residential_apartment",
            "transaction_type": "sale",
            "locality": "Indiranagar",
            "landmark": "Off 100 Feet Road, Indiranagar",
            "full_address": "Unit 501, Sample Crest, HAL 2nd Stage, Indiranagar, Bengaluru 560038",
            "owner_contact_note": "Demo Seller Contact: +91-98000-11003 (disclosed only after seller acceptance)",
            "viewing_instructions": "Weekend viewings with broker escort.",
            "price": 18500000,
            "security_deposit": None,
            "bedrooms": 3,
            "bathrooms": 3,
            "area_sqft": 1820,
            "furnishing": "semi_furnished",
            "amenities": ["2 Covered Car Parks", "Modular Kitchen", "Power Backup", "CCTV"],
        },
        {
            "seed_key": "property-05",
            "owner_id": seller_id,
            "managed_by_broker_id": None,
            "title": "[SAMPLE] 2 BHK Garden-Facing Flat in HSR Layout Sector 2",
            "description": (
                "Fictional sample Bengaluru listing for academic demonstration. "
                "Ideal residential purchase option in HSR Layout with quiet neighborhood access."
            ),
            "property_category": "residential",
            "property_type": "residential_apartment",
            "transaction_type": "sale",
            "locality": "HSR Layout",
            "landmark": "Near 27th Main Road, HSR Layout Sector 2",
            "full_address": "Flat 103, Sample Enclave, Sector 2, HSR Layout, Bengaluru 560102",
            "owner_contact_note": "Demo Seller Direct: +91-98000-11003",
            "viewing_instructions": "By appointment on Saturdays and Sundays.",
            "price": 9800000,
            "security_deposit": None,
            "bedrooms": 2,
            "bathrooms": 2,
            "area_sqft": 1240,
            "furnishing": "semi_furnished",
            "amenities": ["Lift", "Covered Parking", "Rainwater Harvesting", "Security"],
        },
        {
            "seed_key": "property-06",
            "owner_id": landlord_id,
            "managed_by_broker_id": broker_id,
            "title": "[SAMPLE] 1,600 Sq.Ft Plug-and-Play Commercial Office in Koramangala",
            "description": (
                "Fictional sample Bengaluru listing for academic demonstration. "
                "Commercial office space for rent with 24 workstations and conference room."
            ),
            "property_category": "commercial",
            "property_type": "commercial_office",
            "transaction_type": "rent",
            "locality": "Koramangala",
            "landmark": "Near Sony World Signal, Koramangala 4th Block",
            "full_address": "3rd Floor, Sample Tech Hub, 80 Feet Road, Koramangala 4th Block, Bengaluru 560034",
            "owner_contact_note": "Demo Commercial Desk: +91-98000-11004 / Broker +91-98000-11005",
            "viewing_instructions": "Business hours 10 AM - 6 PM after match approval.",
            "price": 115000,
            "security_deposit": 600000,
            "bedrooms": 0,
            "bathrooms": 2,
            "area_sqft": 1600,
            "furnishing": "furnished",
            "amenities": ["24 Workstations", "Conference Room", "100% Power Backup", "Cafeteria Access"],
        },
        {
            "seed_key": "property-07",
            "owner_id": seller_id,
            "managed_by_broker_id": broker_id,
            "title": "[SAMPLE] Ground-Floor Retail Showroom Space on MG Road",
            "description": (
                "Fictional sample Bengaluru listing for academic demonstration. "
                "High-visibility commercial retail property for sale near MG Road Metro."
            ),
            "property_category": "commercial",
            "property_type": "commercial_retail",
            "transaction_type": "sale",
            "locality": "MG Road",
            "landmark": "Near Trinity / MG Road Metro Station",
            "full_address": "Shop G-04, Sample Arcade, Church Street Cross, MG Road, Bengaluru 560001",
            "owner_contact_note": "Demo Seller Commercial: +91-98000-11003",
            "viewing_instructions": "Weekday afternoons post-approval.",
            "price": 32000000,
            "security_deposit": None,
            "bedrooms": 0,
            "bathrooms": 1,
            "area_sqft": 1400,
            "furnishing": "unfurnished",
            "amenities": ["High Street Frontage", "3-Phase Power", "Visitor Parking"],
        },
        {
            "seed_key": "property-08",
            "owner_id": seller_id,
            "managed_by_broker_id": None,
            "title": "[SAMPLE] 4 BHK Independent Villa in Hebbal Lake View Zone",
            "description": (
                "Fictional sample Bengaluru listing for academic demonstration. "
                "Gated community villa for sale in North Bengaluru with private lawn."
            ),
            "property_category": "residential",
            "property_type": "villa",
            "transaction_type": "sale",
            "locality": "Hebbal",
            "landmark": "Near Hebbal Flyover & Outer Ring Road",
            "full_address": "Villa 19, Sample Greenwoods, Sahakara Nagar Road, Hebbal, Bengaluru 560092",
            "owner_contact_note": "Demo Seller: +91-98000-11003",
            "viewing_instructions": "Approved visits only on weekends.",
            "price": 26500000,
            "security_deposit": None,
            "bedrooms": 4,
            "bathrooms": 4,
            "area_sqft": 2850,
            "furnishing": "semi_furnished",
            "amenities": ["Private Lawn", "Clubhouse", "2 Car Parks", "Gated Security"],
        },
        {
            "seed_key": "property-09",
            "owner_id": landlord_id,
            "managed_by_broker_id": broker_id,
            "title": "2 BHK Apartment in Jayanagar",
            "description": (
                "Fictional PLACEZA academic demo listing in Jayanagar. "
                "The illustrative rent is not a verified market valuation. "
                "Includes a balcony, lift access, and covered two-wheeler parking."
            ),
            "property_category": "residential",
            "property_type": "residential_apartment",
            "transaction_type": "rent",
            "locality": "Jayanagar",
            "landmark": "Near Jayanagar 4th Block",
            "full_address": "Fictional Demo Address, Jayanagar, Bengaluru",
            "owner_contact_note": "Fictional demo contact; details remain protected until approval.",
            "viewing_instructions": "Fictional demo viewing instructions; no real viewing is available.",
            "price": 28000,
            "security_deposit": 112000,
            "bedrooms": 2,
            "bathrooms": 2,
            "area_sqft": 1120,
            "furnishing": "semi_furnished",
            "amenities": ["Balcony", "Lift", "Covered Parking", "Security"],
        },
        {
            "seed_key": "property-10",
            "owner_id": landlord_id,
            "managed_by_broker_id": None,
            "title": "3 BHK Apartment on Sarjapur Road",
            "description": (
                "Fictional PLACEZA academic demo listing on Sarjapur Road. "
                "The illustrative rent is not a verified market valuation. "
                "A sample family layout with a utility area and shared amenities."
            ),
            "property_category": "residential",
            "property_type": "residential_apartment",
            "transaction_type": "rent",
            "locality": "Sarjapur Road",
            "landmark": "Near Carmelaram Junction",
            "full_address": "Fictional Demo Address, Sarjapur Road, Bengaluru",
            "owner_contact_note": "Fictional demo contact; details remain protected until approval.",
            "viewing_instructions": "Fictional demo viewing instructions; no real viewing is available.",
            "price": 42000,
            "security_deposit": 168000,
            "bedrooms": 3,
            "bathrooms": 2,
            "area_sqft": 1510,
            "furnishing": "semi_furnished",
            "amenities": ["Lift", "Utility Area", "Power Backup", "Security"],
        },
        {
            "seed_key": "property-11",
            "owner_id": landlord_id,
            "managed_by_broker_id": broker_id,
            "title": "1 BHK Apartment in Electronic City",
            "description": (
                "Fictional PLACEZA academic demo listing in Electronic City. "
                "The illustrative rent is not a verified market valuation. "
                "Compact sample home with lift access and a dedicated parking space."
            ),
            "property_category": "residential",
            "property_type": "residential_apartment",
            "transaction_type": "rent",
            "locality": "Electronic City",
            "landmark": "Near Electronic City Phase 1",
            "full_address": "Fictional Demo Address, Electronic City, Bengaluru",
            "owner_contact_note": "Fictional demo contact; details remain protected until approval.",
            "viewing_instructions": "Fictional demo viewing instructions; no real viewing is available.",
            "price": 16000,
            "security_deposit": 64000,
            "bedrooms": 1,
            "bathrooms": 1,
            "area_sqft": 680,
            "furnishing": "furnished",
            "amenities": ["Lift", "Parking", "Security", "Power Backup"],
        },
        {
            "seed_key": "property-12",
            "owner_id": seller_id,
            "managed_by_broker_id": broker_id,
            "title": "2 BHK Apartment in Marathahalli",
            "description": (
                "Fictional PLACEZA academic demo listing in Marathahalli. "
                "The illustrative sale price is not a verified market valuation. "
                "Sample apartment with a balcony, lift, and community facilities."
            ),
            "property_category": "residential",
            "property_type": "residential_apartment",
            "transaction_type": "sale",
            "locality": "Marathahalli",
            "landmark": "Near Marathahalli Bridge",
            "full_address": "Fictional Demo Address, Marathahalli, Bengaluru",
            "owner_contact_note": "Fictional demo contact; details remain protected until approval.",
            "viewing_instructions": "Fictional demo viewing instructions; no real viewing is available.",
            "price": 8500000,
            "security_deposit": None,
            "bedrooms": 2,
            "bathrooms": 2,
            "area_sqft": 1185,
            "furnishing": "semi_furnished",
            "amenities": ["Balcony", "Lift", "Community Hall", "Security"],
        },
        {
            "seed_key": "property-13",
            "owner_id": seller_id,
            "managed_by_broker_id": None,
            "title": "3 BHK Apartment in Rajajinagar",
            "description": (
                "Fictional PLACEZA academic demo listing in Rajajinagar. "
                "The illustrative sale price is not a verified market valuation. "
                "Sample residence with covered parking and a shared landscaped courtyard."
            ),
            "property_category": "residential",
            "property_type": "residential_apartment",
            "transaction_type": "sale",
            "locality": "Rajajinagar",
            "landmark": "Near Dr. Rajkumar Road",
            "full_address": "Fictional Demo Address, Rajajinagar, Bengaluru",
            "owner_contact_note": "Fictional demo contact; details remain protected until approval.",
            "viewing_instructions": "Fictional demo viewing instructions; no real viewing is available.",
            "price": 14500000,
            "security_deposit": None,
            "bedrooms": 3,
            "bathrooms": 3,
            "area_sqft": 1675,
            "furnishing": "semi_furnished",
            "amenities": ["Covered Parking", "Lift", "Courtyard", "Security"],
        },
        {
            "seed_key": "property-14",
            "owner_id": seller_id,
            "managed_by_broker_id": broker_id,
            "title": "4 BHK Villa in Yelahanka",
            "description": (
                "Fictional PLACEZA academic demo listing in Yelahanka. "
                "The illustrative sale price is not a verified market valuation. "
                "Sample independent villa with a private garden and gated-community access."
            ),
            "property_category": "residential",
            "property_type": "villa",
            "transaction_type": "sale",
            "locality": "Yelahanka",
            "landmark": "Near Yelahanka New Town",
            "full_address": "Fictional Demo Address, Yelahanka, Bengaluru",
            "owner_contact_note": "Fictional demo contact; details remain protected until approval.",
            "viewing_instructions": "Fictional demo viewing instructions; no real viewing is available.",
            "price": 21000000,
            "security_deposit": None,
            "bedrooms": 4,
            "bathrooms": 4,
            "area_sqft": 2640,
            "furnishing": "semi_furnished",
            "amenities": ["Private Garden", "Gated Security", "Covered Parking", "Terrace"],
        },
        {
            "seed_key": "property-15",
            "owner_id": landlord_id,
            "managed_by_broker_id": broker_id,
            "title": "Commercial Office Space in Bellandur",
            "description": (
                "Fictional PLACEZA academic demo office listing in Bellandur. "
                "The illustrative monthly rent is not a verified market valuation. "
                "Sample office floor with meeting space and power backup."
            ),
            "property_category": "commercial",
            "property_type": "commercial_office",
            "transaction_type": "rent",
            "locality": "Bellandur",
            "landmark": "Near Bellandur Lake Road",
            "full_address": "Fictional Demo Address, Bellandur, Bengaluru",
            "owner_contact_note": "Fictional demo contact; details remain protected until approval.",
            "viewing_instructions": "Fictional demo viewing instructions; no real viewing is available.",
            "price": 95000,
            "security_deposit": 475000,
            "bedrooms": None,
            "bathrooms": 2,
            "area_sqft": 1450,
            "furnishing": "furnished",
            "amenities": ["Meeting Room", "Power Backup", "Lift", "Reception Area"],
        },
        {
            "seed_key": "property-16",
            "owner_id": landlord_id,
            "managed_by_broker_id": None,
            "title": "Retail Showroom in Banashankari",
            "description": (
                "Fictional PLACEZA academic demo retail listing in Banashankari. "
                "The illustrative monthly rent is not a verified market valuation. "
                "Sample ground-floor showroom with street-facing display frontage."
            ),
            "property_category": "commercial",
            "property_type": "commercial_retail",
            "transaction_type": "rent",
            "locality": "Banashankari",
            "landmark": "Near Banashankari 2nd Stage",
            "full_address": "Fictional Demo Address, Banashankari, Bengaluru",
            "owner_contact_note": "Fictional demo contact; details remain protected until approval.",
            "viewing_instructions": "Fictional demo viewing instructions; no real viewing is available.",
            "price": 55000,
            "security_deposit": 275000,
            "bedrooms": None,
            "bathrooms": 1,
            "area_sqft": 920,
            "furnishing": "unfurnished",
            "amenities": ["Street Frontage", "Washroom", "Three-Phase Power"],
        },
        {
            "seed_key": "property-17",
            "owner_id": landlord_id,
            "managed_by_broker_id": broker_id,
            "title": "Industrial Workspace in Peenya",
            "description": (
                "Fictional PLACEZA academic demo industrial listing in Peenya. "
                "The illustrative monthly rent is not a verified market valuation. "
                "Sample workspace with loading access and three-phase power."
            ),
            "property_category": "commercial",
            "property_type": "commercial_industrial",
            "transaction_type": "rent",
            "locality": "Peenya",
            "landmark": "Near Peenya Industrial Area Phase 2",
            "full_address": "Fictional Demo Address, Peenya, Bengaluru",
            "owner_contact_note": "Fictional demo contact; details remain protected until approval.",
            "viewing_instructions": "Fictional demo viewing instructions; no real viewing is available.",
            "price": 120000,
            "security_deposit": 600000,
            "bedrooms": None,
            "bathrooms": 2,
            "area_sqft": 3000,
            "furnishing": "unfurnished",
            "amenities": ["Loading Access", "Three-Phase Power", "Goods Lift", "Security"],
        },
        {
            "seed_key": "property-18",
            "owner_id": seller_id,
            "managed_by_broker_id": broker_id,
            "title": "Commercial Office Space in BTM Layout",
            "description": (
                "Fictional PLACEZA academic demo office listing in BTM Layout. "
                "The illustrative sale price is not a verified market valuation. "
                "Sample office unit with lift access and shared visitor parking."
            ),
            "property_category": "commercial",
            "property_type": "commercial_office",
            "transaction_type": "sale",
            "locality": "BTM Layout",
            "landmark": "Near BTM 2nd Stage",
            "full_address": "Fictional Demo Address, BTM Layout, Bengaluru",
            "owner_contact_note": "Fictional demo contact; details remain protected until approval.",
            "viewing_instructions": "Fictional demo viewing instructions; no real viewing is available.",
            "price": 11000000,
            "security_deposit": None,
            "bedrooms": None,
            "bathrooms": 2,
            "area_sqft": 1780,
            "furnishing": "semi_furnished",
            "amenities": ["Lift", "Visitor Parking", "Power Backup", "Reception Area"],
        },
        {
            "seed_key": "property-19",
            "owner_id": seller_id,
            "managed_by_broker_id": None,
            "title": "Retail Showroom in Whitefield",
            "description": (
                "Fictional PLACEZA academic demo retail listing in Whitefield. "
                "The illustrative sale price is not a verified market valuation. "
                "Sample showroom with frontage and a small storage area."
            ),
            "property_category": "commercial",
            "property_type": "commercial_retail",
            "transaction_type": "sale",
            "locality": "Whitefield",
            "landmark": "Near Whitefield Main Road",
            "full_address": "Fictional Demo Address, Whitefield, Bengaluru",
            "owner_contact_note": "Fictional demo contact; details remain protected until approval.",
            "viewing_instructions": "Fictional demo viewing instructions; no real viewing is available.",
            "price": 17500000,
            "security_deposit": None,
            "bedrooms": None,
            "bathrooms": 1,
            "area_sqft": 1250,
            "furnishing": "unfurnished",
            "amenities": ["Street Frontage", "Storage Area", "Washroom"],
        },
        {
            "seed_key": "property-20",
            "owner_id": seller_id,
            "managed_by_broker_id": broker_id,
            "title": "Commercial Building in JP Nagar",
            "description": (
                "Fictional PLACEZA academic demo commercial building in JP Nagar. "
                "The illustrative sale price is not a verified market valuation. "
                "Sample multi-level property with parking and utility access."
            ),
            "property_category": "commercial",
            "property_type": "commercial_building",
            "transaction_type": "sale",
            "locality": "JP Nagar",
            "landmark": "Near JP Nagar 7th Phase",
            "full_address": "Fictional Demo Address, JP Nagar, Bengaluru",
            "owner_contact_note": "Fictional demo contact; details remain protected until approval.",
            "viewing_instructions": "Fictional demo viewing instructions; no real viewing is available.",
            "price": 24000000,
            "security_deposit": None,
            "bedrooms": None,
            "bathrooms": 3,
            "area_sqft": 3250,
            "furnishing": "unfurnished",
            "amenities": ["Parking", "Utility Access", "Three-Phase Power", "Security"],
        },
    ]


def _ensure_sample_users(session: Session) -> dict[str, User]:
    """Reuse existing demo accounts and create only missing accounts needed for seeding."""
    has_users = session.scalar(select(User.id).limit(1)) is not None
    needed_roles = {"seller", "landlord", "broker"}
    user_data_to_check = (
        SAMPLE_USERS if not has_users else [u for u in SAMPLE_USERS if u["role"] in needed_roles]
    )

    role_map: dict[str, User] = {}
    password_hash: str | None = None
    for user_data in user_data_to_check:
        user = session.scalar(select(User).where(User.email == user_data["email"]))
        if user is not None:
            if user.role != user_data["role"]:
                raise ValueError(
                    f"Cannot seed demo properties: {user.email} has role {user.role!r}, "
                    f"expected {user_data['role']!r}. Existing user data was not changed."
                )
            role_map[user.role] = user
            continue

        if password_hash is None:
            password_hash = hash_password(DEMO_PASSWORD)
        user = User(
            full_name=user_data["full_name"],
            email=user_data["email"],
            phone=user_data["phone"],
            password_hash=password_hash,
            role=user_data["role"],
            city="Bengaluru",
            is_active=True,
            token_version=1,
        )
        session.add(user)
        role_map[user.role] = user

    session.flush()
    return role_map


def _find_legacy_seed_property(session: Session, definition: dict) -> Property | None:
    """Find an unregistered legacy demo row by stable listing attributes, never by its DB ID."""
    matches = session.scalars(
        select(Property).where(
            Property.is_sample_data.is_(True),
            Property.title == definition["title"],
            Property.locality == definition["locality"],
            Property.property_category == definition["property_category"],
            Property.property_type == definition["property_type"],
            Property.transaction_type == definition["transaction_type"],
            Property.price == definition["price"],
            Property.bedrooms == definition["bedrooms"],
            Property.area_sqft == definition["area_sqft"],
        )
    ).all()
    if len(matches) > 1:
        raise RuntimeError(
            f"Cannot safely map demo seed {definition['seed_key']}: "
            "multiple existing sample listings have the same seed attributes."
        )
    return matches[0] if matches else None


def _get_or_create_seed_property(session: Session, definition: dict) -> Property:
    seed_key = definition["seed_key"]
    seed_record = session.get(DemoPropertySeed, seed_key)
    if seed_record is not None:
        prop = session.get(Property, seed_record.property_id)
        if prop is None or not prop.is_sample_data:
            raise RuntimeError(
                f"Demo seed {seed_key} points to a missing or non-sample property; "
                "the existing record was not changed."
            )
        return prop

    prop = _find_legacy_seed_property(session, definition)
    if prop is None:
        property_fields = {
            key: value
            for key, value in definition.items()
            if key not in {"seed_key", "amenities"}
        }
        prop = Property(
            **property_fields,
            city="Bengaluru",
            amenities_json=json.dumps(definition["amenities"]),
            listing_status="active",
            verification_status="unverified_sample",
            is_sample_data=True,
        )
        session.add(prop)
        session.flush()

    prior_mapping = session.scalar(
        select(DemoPropertySeed).where(DemoPropertySeed.property_id == prop.id)
    )
    if prior_mapping is not None:
        raise RuntimeError(
            f"Property {prop.id} is already registered as {prior_mapping.seed_key}, "
            f"not {seed_key}; no duplicate was created."
        )

    session.add(DemoPropertySeed(seed_key=seed_key, property_id=prop.id))
    session.flush()
    return prop


def _sync_seed_images(session: Session, prop: Property, seed_key: str) -> None:
    image_root = "/images/properties/PLACEZA_Property_Images"
    captions = {
        "exterior": "AI-generated illustrative exterior; not an actual property photo.",
        "interior": "AI-generated illustrative interior; not an actual property photo.",
        "gallery": "AI-generated illustrative gallery view; not an actual property photo.",
    }
    images = session.scalars(
        select(PropertyImage).where(PropertyImage.property_id == prop.id)
    ).all()

    for image_type in ("exterior", "interior", "gallery"):
        image_url = f"{image_root}/{seed_key}/{image_type}.jpg"
        image = next((item for item in images if item.image_url == image_url), None)
        if image is None and image_type == "exterior":
            image = next(
                (
                    item
                    for item in images
                    if (item.caption or "").startswith("Sample placeholder preview")
                ),
                None,
            )

        if image is None:
            image = PropertyImage(
                property_id=prop.id,
                image_url=image_url,
                caption=captions[image_type],
                is_primary=image_type == "exterior",
                is_restricted=False,
            )
            session.add(image)
            images.append(image)
        else:
            image.image_url = image_url
            image.caption = captions[image_type]
            image.is_primary = image_type == "exterior"
            image.is_restricted = False


def init_db(db: Session | None = None, seed: bool = True) -> None:
    """Create missing tables and safely seed any missing fictional demo listings."""
    bind = db.get_bind() if db is not None else engine
    Base.metadata.create_all(bind=bind)
    if not seed:
        return

    owns_session = db is None
    session = db or SessionLocal()
    try:
        role_map = _ensure_sample_users(session)
        sample_props = _build_sample_properties(
            seller_id=role_map["seller"].id,
            landlord_id=role_map["landlord"].id,
            broker_id=role_map["broker"].id,
        )

        for definition in sample_props:
            prop = _get_or_create_seed_property(session, definition)
            _sync_seed_images(session, prop, definition["seed_key"])

        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        if owns_session:
            session.close()

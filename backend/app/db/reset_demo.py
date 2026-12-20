"""Safe CLI helper to reset demo accounts and sample Bengaluru listings for demonstration."""

import argparse
from sqlalchemy import select

from app.core.config import settings
from app.core.security import hash_password
from app.db.database import Base, SessionLocal, engine
from app.db.init_db import SAMPLE_USERS, init_db
from app.db.models import User


def reset_demo_accounts(password: str | None = None, fresh: bool = False) -> None:
    """Ensure all 6 demo accounts are active and reset to the configured demo password."""
    target_password = password or settings.demo_user_password
    if fresh:
        Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    hashed = hash_password(target_password)

    with SessionLocal() as db:
        existing_any = db.scalar(select(User.id).limit(1))
        if existing_any is None:
            init_db(db=db, seed=True)
            print("Database initialized and seeded with 6 demo accounts and 8 sample Bengaluru listings.")
            return

        for user_data in SAMPLE_USERS:
            user = db.scalar(select(User).where(User.email == user_data["email"]))
            if user is None:
                user = User(
                    full_name=user_data["full_name"],
                    email=user_data["email"],
                    phone=user_data["phone"],
                    password_hash=hashed,
                    role=user_data["role"],
                    city="Bengaluru",
                    is_active=True,
                    token_version=1,
                )
                db.add(user)
            else:
                user.password_hash = hashed
                user.role = user_data["role"]
                user.is_active = True
                user.token_version += 1
        db.commit()
    print("Demo accounts reset and active. Existing user session tokens invalidated.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Reset PLACEZA demo accounts safely.")
    parser.add_argument("--password", help="Override demo password (defaults to DEMO_USER_PASSWORD env).")
    parser.add_argument(
        "--fresh",
        action="store_true",
        help="Drop and recreate all tables before seeding clean sample data (destructive).",
    )
    args = parser.parse_args()
    reset_demo_accounts(password=args.password, fresh=args.fresh)

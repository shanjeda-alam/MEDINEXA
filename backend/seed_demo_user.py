"""Idempotent local development seed script for Doctor SphareAi.

Usage:
  python seed_demo_user.py
  python seed_demo_user.py --reset-password
"""

import argparse

from app.database import Base, SessionLocal, engine
from app.models import PatientProfile, User
from app.security import hash_password

DEMO_FULL_NAME = "Shanjida Demo Patient"
DEMO_EMAIL = "shanjida@gmail.com"
DEMO_PASSWORD = "12345678"


def seed_demo_user(reset_password: bool = False) -> None:
    Base.metadata.create_all(bind=engine)

    db = SessionLocal()
    try:
        existing = db.query(User).filter(User.email == DEMO_EMAIL).first()
        if existing:
            if reset_password:
                existing.password_hash = hash_password(DEMO_PASSWORD)
                db.commit()
                print(f"Password safely reset (hashed) for existing demo user: {DEMO_EMAIL}")
            else:
                print(
                    f"Demo user '{DEMO_EMAIL}' already exists (id={existing.id}). "
                    "No duplicate created."
                )
                print(
                    "To safely reset this demo account's password, run:\n"
                    "  python seed_demo_user.py --reset-password"
                )
            return

        user = User(
            full_name=DEMO_FULL_NAME,
            email=DEMO_EMAIL,
            password_hash=hash_password(DEMO_PASSWORD),
        )
        db.add(user)
        db.flush()

        profile = PatientProfile(
            user_id=user.id,
            blood_group="O+",
            division="Dhaka",
            district="Dhaka",
            area="Dhanmondi",
        )
        db.add(profile)
        db.commit()
        print(f"Created local development demo user: {DEMO_EMAIL} (id={user.id})")
    finally:
        db.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Seed local development demo user.")
    parser.add_argument(
        "--reset-password",
        action="store_true",
        help="Safely re-hash and reset the demo user's password if the account already exists.",
    )
    args = parser.parse_args()
    seed_demo_user(reset_password=args.reset_password)

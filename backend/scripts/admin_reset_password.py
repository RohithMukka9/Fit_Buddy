import argparse
import getpass
import os
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.database import SessionLocal  # noqa: E402
from app.models import UserProfile  # noqa: E402
from app.services.auth_service import hash_password  # noqa: E402


def parse_args():
    parser = argparse.ArgumentParser(
        description="Reset a Fit Buddy user's password by email.",
    )
    parser.add_argument(
        "--email",
        required=True,
        help="User email address to reset.",
    )
    parser.add_argument(
        "--password",
        help="New password. If omitted, the script prompts securely.",
    )
    return parser.parse_args()


def main():
    if not os.getenv("DATABASE_URL"):
        raise SystemExit("DATABASE_URL is not set.")

    args = parse_args()
    password = args.password or getpass.getpass("New password: ")

    if len(password) < 8:
        raise SystemExit("Password must be at least 8 characters.")

    db = SessionLocal()
    try:
        user = db.query(UserProfile).filter(
            UserProfile.email == args.email.strip()
        ).first()

        if not user:
            raise SystemExit("No user found for that email.")

        user.hashed_password = hash_password(password)
        db.commit()
        print(f"Password reset successful for {user.email}.")
    finally:
        db.close()


if __name__ == "__main__":
    main()

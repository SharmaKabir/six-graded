"""One-off administrator setup. Reads ADMIN_NAME, ADMIN_EMAIL and ADMIN_PASSWORD from the environment."""
import os
import sys

import crud
from auth import hash_password
from database import Base, SessionLocal, engine


def main() -> int:
    email = os.getenv("ADMIN_EMAIL", "").strip().lower()
    password = os.getenv("ADMIN_PASSWORD", "")
    name = os.getenv("ADMIN_NAME", "Administrator").strip()
    if not email or len(password) < 8:
        print("Set ADMIN_EMAIL and ADMIN_PASSWORD (min 8 characters) before running.")
        return 1

    Base.metadata.create_all(bind=engine)
    with SessionLocal() as db:
        if crud.get_user_by_email(db, email):
            print("An account with that email already exists; nothing to do.")
            return 0
        crud.create_user(db, name, email, hash_password(password), role="admin")
    print(f"Administrator account created for {email}.")
    return 0


if __name__ == "__main__":
    sys.exit(main())

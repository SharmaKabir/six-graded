"""Load the two demo accounts used for manual testing and Swagger demos.

    kabir@example.com / kabir   (normal user)
    admin@example.com / admin   (administrator)

Safe to run repeatedly: an existing account has its password reset, role fixed and is re-activated.
These passwords are deliberately short for demos and bypass the 8-character rule of POST /register,
so never use this script against a real deployment.
"""
from sqlalchemy.orm import Session

import crud
from auth import hash_password
from database import Base, SessionLocal, engine

DEMO_ACCOUNTS = [
    {"name": "Kabir Sharma", "email": "kabir@example.com", "password": "kabir", "role": "user"},
    {"name": "Administrator", "email": "admin@example.com", "password": "admin", "role": "admin"},
]


def seed(db: Session) -> list[tuple[str, str]]:
    outcome = []
    for account in DEMO_ACCOUNTS:
        hashed = hash_password(account["password"])
        user = crud.get_user_by_email(db, account["email"])
        if user is None:
            crud.create_user(db, account["name"], account["email"], hashed, role=account["role"])
            outcome.append((account["email"], "created"))
        else:
            user.password = hashed
            user.role = account["role"]
            user.is_active = True
            db.commit()
            outcome.append((account["email"], "updated"))
    return outcome


def main() -> None:
    Base.metadata.create_all(bind=engine)
    with SessionLocal() as db:
        for email, action in seed(db):
            print(f"{action}: {email}")


if __name__ == "__main__":
    main()

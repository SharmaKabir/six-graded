import os
from pathlib import Path

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker

BASE_DIR = Path(__file__).resolve().parent
DATABASE_URL = os.getenv("DATABASE_URL", f"sqlite:///{BASE_DIR / 'support_tickets.db'}")

# hide_parameters keeps bound values (e.g. password hashes) out of SQLAlchemy error messages and logs.
engine = create_engine(
    DATABASE_URL,
    connect_args={"check_same_thread": False},
    hide_parameters=True,
)
SessionLocal = sessionmaker(bind=engine, autocommit=False, autoflush=False)


class Base(DeclarativeBase):
    pass


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

import os
import tempfile
from pathlib import Path

# Must be set before the application modules are imported so tests never touch the real DB or log.
_TMP = Path(tempfile.mkdtemp(prefix="tickets_tests_"))
os.environ["BCRYPT_ROUNDS"] = "4"  # fast hashing; production default is 12
os.environ["SESSION_SECRET"] = "test-only-session-secret"
os.environ["DATABASE_URL"] = f"sqlite:///{_TMP / 'unused.db'}"
os.environ["LOG_FILE"] = str(_TMP / "test_application.log")

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import create_engine  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402
from sqlalchemy.pool import StaticPool  # noqa: E402

import cache  # noqa: E402
import crud  # noqa: E402
from auth import hash_password  # noqa: E402
from database import Base, get_db  # noqa: E402
from main import app  # noqa: E402

ADMIN_EMAIL = "admin@example.com"
ADMIN_PASSWORD = "Admin@12345"
USER_PASSWORD = "Support@123"
TICKET = {
    "title": "Unable to access email",
    "description": "The email application displays an access error.",
    "category": "Technical",
    "priority": "Medium",
}


@pytest.fixture()
def session_factory():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
        hide_parameters=True,
    )
    Base.metadata.create_all(bind=engine)
    return sessionmaker(bind=engine, autocommit=False, autoflush=False)


@pytest.fixture()
def make_client(session_factory):
    """Factory returning independent clients (separate cookie jars) on the same test database."""

    def override_get_db():
        db = session_factory()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    cache.clear_cache()

    def factory(raise_server_exceptions: bool = False) -> TestClient:
        return TestClient(app, raise_server_exceptions=raise_server_exceptions)

    yield factory
    app.dependency_overrides.clear()
    cache.clear_cache()


@pytest.fixture()
def client(make_client):
    return make_client()


@pytest.fixture()
def admin_user(session_factory):
    with session_factory() as db:
        return crud.create_user(db, "Admin", ADMIN_EMAIL, hash_password(ADMIN_PASSWORD), role="admin")


def register(client, email="asha@example.com", name="Asha Rao", password=USER_PASSWORD):
    return client.post("/register", json={"name": name, "email": email, "password": password})


def login(client, email="asha@example.com", password=USER_PASSWORD):
    return client.post("/login", json={"email": email, "password": password})


@pytest.fixture()
def user_client(client):
    assert register(client).status_code == 201
    assert login(client).status_code == 200
    return client


@pytest.fixture()
def second_user_client(make_client):
    other = make_client()
    register(other, email="ravi@example.com", name="Ravi Kumar")
    login(other, email="ravi@example.com")
    return other


@pytest.fixture()
def admin_client(make_client, admin_user):
    admin = make_client()
    assert login(admin, ADMIN_EMAIL, ADMIN_PASSWORD).status_code == 200
    return admin

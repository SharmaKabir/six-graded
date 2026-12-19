"""MagicMock tests: the database session dependency (get_db) is replaced via app.dependency_overrides."""
import logging
from datetime import datetime
from unittest.mock import MagicMock

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.exc import OperationalError, SQLAlchemyError

import cache
from auth import get_current_user
from database import get_db
from main import app
from models import SupportTicket, User

NOW = datetime(2026, 12, 16, 10, 30)
PAYLOAD = {
    "title": "Unable to access email",
    "description": "The email application displays an access error.",
    "category": "Technical",
    "priority": "Medium",
}


def fake_ticket(ticket_id=1, user_id=1, **overrides):
    ticket = MagicMock(spec=SupportTicket)
    values = {
        "id": ticket_id,
        "title": PAYLOAD["title"],
        "description": PAYLOAD["description"],
        "category": "Technical",
        "priority": "Medium",
        "status": "Open",
        "user_id": user_id,
        "created_at": NOW,
        "updated_at": NOW,
        **overrides,
    }
    for name, value in values.items():
        setattr(ticket, name, value)
    return ticket


def fake_user(role="user", user_id=1):
    user = MagicMock(spec=User)
    user.id = user_id
    user.name = "Asha Rao"
    user.role = role
    return user


@pytest.fixture(autouse=True)
def reset(caplog):
    caplog.set_level(logging.INFO, logger="support_tickets")
    cache.clear_cache()
    yield
    app.dependency_overrides.clear()
    cache.clear_cache()


@pytest.fixture()
def db():
    """A MagicMock standing in for the SQLAlchemy session, injected through dependency_overrides."""
    session = MagicMock(name="Session")
    app.dependency_overrides[get_db] = lambda: session
    app.dependency_overrides[get_current_user] = lambda: fake_user()
    return session


@pytest.fixture()
def client():
    return TestClient(app, raise_server_exceptions=False)


def error_logs(caplog, text):
    return [r for r in caplog.records if r.levelname == "ERROR" and text in r.getMessage()]


# ---------- Test 1-3: mocked GET / GET not found / POST ----------

def test_mock_get_ticket_success(client, db):
    db.get.return_value = fake_ticket(ticket_id=1)

    response = client.get("/tickets/1")

    assert response.status_code == 200
    assert response.json()["id"] == 1
    assert response.json()["title"] == PAYLOAD["title"]
    assert response.json()["status"] == "Open"
    db.get.assert_called_once_with(SupportTicket, 1)


def test_mock_get_ticket_not_found(client, db, caplog):
    db.get.return_value = None

    response = client.get("/tickets/42")

    assert response.status_code == 404
    assert response.json() == {"detail": "Ticket not found"}
    db.get.assert_called_once_with(SupportTicket, 42)
    assert any(r.levelname == "WARNING" and "Ticket not found" in r.getMessage() for r in caplog.records)


def test_mock_post_ticket_created(client, db):
    def assign_generated_fields(obj):
        obj.id = 7
        obj.created_at = NOW
        obj.updated_at = NOW

    db.refresh.side_effect = assign_generated_fields

    response = client.post("/tickets", json=PAYLOAD)

    assert response.status_code == 201
    assert response.json()["id"] == 7
    assert response.json()["title"] == PAYLOAD["title"]
    assert response.json()["status"] == "Open"
    assert response.json()["user_id"] == 1
    saved = db.add.call_args.args[0]
    assert (saved.user_id, saved.title, saved.priority) == (1, PAYLOAD["title"], "Medium")
    db.add.assert_called_once()
    db.commit.assert_called_once()


def test_mock_list_uses_cache_and_avoids_database(client, db):
    db.scalars.return_value = [fake_ticket()]

    first = client.get("/tickets")
    second = client.get("/tickets")

    assert first.status_code == 200
    assert first.json() == second.json()
    db.scalars.assert_called_once()


# ---------- Test 4 / E01-E06: mocked failures ----------

def test_mock_exception_database_error_on_create(client, db, caplog):
    """E01"""
    db.commit.side_effect = SQLAlchemyError("secret internal detail")

    response = client.post("/tickets", json=PAYLOAD)

    assert response.status_code == 500
    assert response.json() == {"detail": "Database operation failed"}
    assert "secret internal detail" not in response.text
    assert error_logs(caplog, "Database operation failed: POST /tickets")
    db.rollback.assert_called_once()


def test_mock_exception_database_error_on_retrieval(client, db, caplog):
    """E02"""
    db.scalars.side_effect = SQLAlchemyError("boom")

    response = client.get("/tickets")

    assert response.status_code == 500
    assert response.json() == {"detail": "Database operation failed"}
    assert error_logs(caplog, "Database operation failed: GET /tickets")


def test_mock_exception_unexpected_on_update(client, db, caplog):
    """E03"""
    db.get.return_value = fake_ticket()
    db.commit.side_effect = RuntimeError("unexpected failure")

    response = client.put("/tickets/1", json=PAYLOAD)

    assert response.status_code == 500
    assert response.json() == {"detail": "An unexpected error occurred"}
    assert "unexpected failure" not in response.text
    assert error_logs(caplog, "Unexpected application exception: PUT /tickets/1")


def test_mock_exception_unexpected_on_delete(client, db, caplog):
    """E04"""
    db.get.return_value = fake_ticket()
    db.delete.side_effect = RuntimeError("unexpected failure")

    response = client.delete("/tickets/1")

    assert response.status_code == 500
    assert response.json() == {"detail": "An unexpected error occurred"}
    assert error_logs(caplog, "Unexpected application exception: DELETE /tickets/1")


def test_mock_exception_failed_update_does_not_invalidate_cache(client, db):
    db.scalars.return_value = [fake_ticket()]
    client.get("/tickets")
    db.get.return_value = fake_ticket()
    db.commit.side_effect = SQLAlchemyError("boom")

    assert client.patch("/tickets/1", json={"priority": "High"}).status_code == 500
    client.get("/tickets")

    db.scalars.assert_called_once()


def test_mock_exception_dependency_raises_arbitrary_error(client, db, caplog):
    """E05: the mocked session raises; the application handles it safely."""
    db.get.side_effect = ValueError("mock failure")

    response = client.get("/tickets/1")

    assert response.status_code == 500
    assert response.json() == {"detail": "An unexpected error occurred"}
    assert "mock failure" not in response.text
    assert error_logs(caplog, "Unexpected application exception: GET /tickets/1")
    db.get.assert_called_once_with(SupportTicket, 1)


def test_mock_exception_db_session_dependency_fails(client, caplog):
    """E06: the DB session dependency itself fails."""

    def broken_db():
        raise OperationalError("SELECT 1", {}, Exception("disk I/O error at /var/db"))
        yield

    app.dependency_overrides[get_db] = broken_db

    response = client.get("/tickets")

    assert response.status_code == 500
    assert response.json() == {"detail": "Database operation failed"}
    assert "disk I/O" not in response.text
    assert error_logs(caplog, "Database operation failed: GET /tickets")


def test_unexpected_exception_outside_endpoint_uses_global_handler(client, caplog):
    def broken_auth():
        raise RuntimeError("auth backend down")

    app.dependency_overrides[get_current_user] = broken_auth

    response = client.get("/dashboard")

    assert response.status_code == 500
    assert response.json() == {"detail": "An unexpected error occurred"}
    assert "auth backend down" not in response.text
    assert error_logs(caplog, "Unexpected application exception: GET /dashboard")

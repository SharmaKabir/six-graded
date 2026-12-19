import logging

import pytest
from conftest import ADMIN_EMAIL, ADMIN_PASSWORD, TICKET, USER_PASSWORD, login, register

import cache
from auth import hash_password, verify_password


@pytest.fixture(autouse=True)
def capture_app_logs(caplog):
    caplog.set_level(logging.INFO, logger="support_tickets")


def create_ticket(client, **overrides):
    return client.post("/tickets", json={**TICKET, **overrides})


def log_levels(caplog, text):
    return {r.levelname for r in caplog.records if text in r.getMessage()}


# ---------- Registration and login ----------

def test_register_success_hides_password(client, caplog):
    response = register(client)
    assert response.status_code == 201
    user = response.json()["user"]
    assert user["email"] == "asha@example.com"
    assert user["role"] == "user"
    assert user["is_active"] is True
    assert "password" not in user
    assert "INFO" in log_levels(caplog, "New user registered")


def test_password_is_hashed_in_database(client, session_factory):
    register(client)
    from models import User

    with session_factory() as db:
        stored = db.query(User).one().password
    assert stored != USER_PASSWORD
    assert verify_password(USER_PASSWORD, stored)
    assert not verify_password("wrong", stored)


@pytest.mark.parametrize(
    "payload",
    [
        {"name": "Asha", "email": "asha.example.com", "password": USER_PASSWORD},
        {"email": "asha@example.com", "password": USER_PASSWORD},
        {"name": "Asha", "email": "asha@example.com"},
        {"name": "   ", "email": "asha@example.com", "password": USER_PASSWORD},
        {"name": "Asha", "email": "asha@example.com", "password": "short"},
    ],
)
def test_register_invalid_payload_returns_422(client, payload, caplog):
    assert client.post("/register", json=payload).status_code == 422
    assert "WARNING" in log_levels(caplog, "Invalid request data")


def test_register_duplicate_email_returns_409(client):
    register(client)
    response = register(client)
    assert response.status_code == 409
    assert response.json() == {"detail": "Email already registered"}


def test_register_cannot_assign_admin_role(client, session_factory):
    payload = {"name": "Eve", "email": "eve@example.com", "password": USER_PASSWORD, "role": "admin"}
    assert client.post("/register", json=payload).status_code == 422

    from models import User

    with session_factory() as db:
        assert db.query(User).count() == 0


def test_login_success_creates_session(client, caplog):
    register(client)
    response = login(client)
    assert response.status_code == 200
    assert "session" in client.cookies
    assert client.get("/dashboard").status_code == 200
    assert "INFO" in log_levels(caplog, "User logged in successfully")


@pytest.mark.parametrize(
    "email,password",
    [("asha@example.com", "WrongPassword"), ("unknown@example.com", USER_PASSWORD)],
)
def test_login_failure_returns_401(client, email, password, caplog):
    register(client)
    response = login(client, email, password)
    assert response.status_code == 401
    assert response.json() == {"detail": "Invalid email or password"}
    assert "WARNING" in log_levels(caplog, "Invalid login credentials")


def test_login_inactive_user_is_rejected(client, session_factory):
    register(client)
    from models import User

    with session_factory() as db:
        db.query(User).one().is_active = False
        db.commit()
    assert login(client).status_code == 403


# ---------- Sessions ----------

def test_protected_endpoint_without_login_returns_401(client, caplog):
    response = client.get("/dashboard")
    assert response.status_code == 401
    assert response.json() == {"detail": "Authentication required"}
    assert "WARNING" in log_levels(caplog, "Unauthorized access attempt")


def test_logout_clears_session(user_client, caplog):
    assert user_client.get("/tickets").status_code == 200
    assert user_client.post("/logout").status_code == 200
    assert user_client.get("/tickets").status_code == 401
    assert "INFO" in log_levels(caplog, "User logged out")


# ---------- Ticket CRUD ----------

def test_create_ticket_uses_session_user_not_body(user_client, caplog):
    response = create_ticket(user_client, user_id=999, status="Closed")
    assert response.status_code == 201
    body = response.json()
    assert body["status"] == "Open"
    assert body["user_id"] != 999
    assert {"id", "created_at", "updated_at"} <= body.keys()
    assert "INFO" in log_levels(caplog, "Ticket created successfully")


@pytest.mark.parametrize(
    "overrides",
    [{"title": None}, {"description": ""}, {"description": "   "}, {"priority": "Urgent"}, {"category": "Accounts"}],
)
def test_create_ticket_validation_errors(user_client, overrides):
    payload = {**TICKET, **overrides}
    payload = {k: v for k, v in payload.items() if v is not None}
    assert user_client.post("/tickets", json=payload).status_code == 422


def test_list_tickets_returns_only_own(user_client, second_user_client):
    create_ticket(user_client, title="Mine")
    create_ticket(second_user_client, title="Theirs")
    titles = [t["title"] for t in user_client.get("/tickets").json()]
    assert titles == ["Mine"]


def test_get_ticket_details(user_client):
    ticket_id = create_ticket(user_client).json()["id"]
    response = user_client.get(f"/tickets/{ticket_id}")
    assert response.status_code == 200
    assert response.json()["title"] == TICKET["title"]


def test_put_replaces_editable_fields(user_client):
    ticket_id = create_ticket(user_client).json()["id"]
    new = {**TICKET, "description": "The issue still occurs after restarting.", "priority": "High"}
    response = user_client.put(f"/tickets/{ticket_id}", json=new)
    assert response.status_code == 200
    assert response.json()["priority"] == "High"
    assert response.json()["description"] == new["description"]
    assert response.json()["status"] == "Open"


def test_put_requires_all_fields(user_client):
    ticket_id = create_ticket(user_client).json()["id"]
    assert user_client.put(f"/tickets/{ticket_id}", json={"priority": "High"}).status_code == 422


def test_patch_updates_only_sent_fields(user_client):
    original = create_ticket(user_client).json()
    response = user_client.patch(f"/tickets/{original['id']}", json={"priority": "High"})
    assert response.status_code == 200
    updated = response.json()
    assert updated["priority"] == "High"
    for field in ("title", "description", "category", "status", "user_id"):
        assert updated[field] == original[field]


@pytest.mark.parametrize("body", [{}, {"title": None}, {"category": "Accounts"}])
def test_patch_invalid_body_returns_422(user_client, body):
    ticket_id = create_ticket(user_client).json()["id"]
    assert user_client.patch(f"/tickets/{ticket_id}", json=body).status_code == 422


def test_user_cannot_change_status_via_patch(user_client):
    ticket_id = create_ticket(user_client).json()["id"]
    response = user_client.patch(f"/tickets/{ticket_id}", json={"priority": "Low", "status": "Closed"})
    assert response.json()["status"] == "Open"


def test_delete_ticket(user_client, caplog):
    ticket_id = create_ticket(user_client).json()["id"]
    assert user_client.delete(f"/tickets/{ticket_id}").status_code == 200
    assert user_client.get(f"/tickets/{ticket_id}").status_code == 404
    assert "INFO" in log_levels(caplog, "Ticket deleted")


@pytest.mark.parametrize(
    "method,kwargs",
    [
        ("get", {}),
        ("put", {"json": TICKET}),
        ("patch", {"json": {"priority": "Low"}}),
        ("delete", {}),
    ],
)
def test_missing_ticket_returns_404(user_client, method, kwargs, caplog):
    response = getattr(user_client, method)("/tickets/9999", **kwargs)
    assert response.status_code == 404
    assert response.json() == {"detail": "Ticket not found"}
    assert "WARNING" in log_levels(caplog, "Ticket not found")


# ---------- Ownership: cross-user access is consistently 403 ----------

@pytest.mark.parametrize(
    "method,kwargs",
    [
        ("get", {}),
        ("put", {"json": TICKET}),
        ("patch", {"json": {"priority": "Low"}}),
        ("delete", {}),
    ],
)
def test_other_users_ticket_is_forbidden(user_client, second_user_client, method, kwargs, caplog):
    ticket_id = create_ticket(user_client).json()["id"]
    response = getattr(second_user_client, method)(f"/tickets/{ticket_id}", **kwargs)
    assert response.status_code == 403
    assert response.json() == {"detail": "You do not have permission to access this resource"}
    assert "WARNING" in log_levels(caplog, "Forbidden access")
    assert user_client.get(f"/tickets/{ticket_id}").json()["priority"] == "Medium"


# ---------- Dashboards and admin ----------

def test_user_dashboard(user_client):
    first = create_ticket(user_client).json()
    create_ticket(user_client, title="Second")
    create_ticket(user_client, title="Third")
    user_client.patch(f"/tickets/{first['id']}", json={"priority": "Low"})

    body = user_client.get("/dashboard").json()
    assert body["user_name"] == "Asha Rao"
    assert body["total_tickets"] == 3
    assert body["open_tickets"] == 3
    assert body["in_progress_tickets"] == 0
    assert len(body["recent_tickets"]) == 3
    assert str(body["user_id"]) in body["message"] and "Asha Rao" in body["message"]


def test_normal_user_cannot_access_admin_endpoints(user_client, admin_user, caplog):
    for method, path, kwargs in [
        ("get", "/admin/dashboard", {}),
        ("get", "/admin/users", {}),
        ("get", "/admin/tickets", {}),
        ("patch", "/admin/tickets/1", {"json": {"status": "Closed"}}),
    ]:
        assert getattr(user_client, method)(path, **kwargs).status_code == 403
    assert "WARNING" in log_levels(caplog, "Forbidden access")


def test_admin_endpoints_require_login(client):
    assert client.get("/admin/dashboard").status_code == 401


def test_admin_cannot_use_user_dashboard_or_create_tickets(admin_client):
    assert admin_client.get("/dashboard").status_code == 403
    assert create_ticket(admin_client).status_code == 403


def test_admin_dashboard_users_and_tickets(user_client, admin_client):
    ticket_id = create_ticket(user_client).json()["id"]
    create_ticket(user_client, title="Another")
    admin_client.patch(f"/admin/tickets/{ticket_id}", json={"status": "Resolved"})

    dashboard = admin_client.get("/admin/dashboard").json()
    assert dashboard == {
        "total_users": 2,
        "total_tickets": 2,
        "open_tickets": 1,
        "in_progress_tickets": 0,
        "resolved_tickets": 1,
        "closed_tickets": 0,
    }

    users = admin_client.get("/admin/users").json()
    assert {u["email"] for u in users} == {ADMIN_EMAIL, "asha@example.com"}
    assert all("password" not in u for u in users)

    tickets = admin_client.get("/admin/tickets").json()
    assert len(tickets) == 2
    assert tickets[0]["owner"]["email"] == "asha@example.com"
    assert "password" not in tickets[0]["owner"]


def test_admin_updates_status_and_priority(user_client, admin_client, caplog):
    ticket_id = create_ticket(user_client).json()["id"]
    response = admin_client.patch(f"/admin/tickets/{ticket_id}", json={"status": "In Progress"})
    assert response.json()["status"] == "In Progress"
    assert response.json()["priority"] == "Medium"

    response = admin_client.patch(f"/admin/tickets/{ticket_id}", json={"priority": "High"})
    assert response.json()["priority"] == "High"
    assert response.json()["status"] == "In Progress"
    assert "INFO" in log_levels(caplog, "Administrator updated ticket")


@pytest.mark.parametrize("body", [{}, {"status": "Done"}, {"priority": "Urgent"}])
def test_admin_patch_validation(admin_client, body):
    assert admin_client.patch("/admin/tickets/1", json=body).status_code == 422


def test_admin_can_view_and_delete_any_ticket(user_client, admin_client):
    ticket_id = create_ticket(user_client).json()["id"]
    assert admin_client.get(f"/tickets/{ticket_id}").status_code == 200
    assert admin_client.delete(f"/tickets/{ticket_id}").status_code == 200
    assert user_client.get(f"/tickets/{ticket_id}").status_code == 404


def test_admin_patch_missing_ticket_returns_404(admin_client):
    assert admin_client.patch("/admin/tickets/9999", json={"status": "Closed"}).status_code == 404


# ---------- Caching ----------

def test_ticket_list_is_cached_and_invalidated(user_client, monkeypatch):
    import crud

    calls = []
    original = crud.list_tickets_by_user

    def counting(db, user_id):
        calls.append(user_id)
        return original(db, user_id)

    monkeypatch.setattr(crud, "list_tickets_by_user", counting)

    create_ticket(user_client)
    user_client.get("/tickets")
    user_client.get("/tickets")
    assert len(calls) == 1

    ticket_id = create_ticket(user_client, title="New").json()["id"]
    assert len(user_client.get("/tickets").json()) == 2
    assert len(calls) == 2

    user_client.patch(f"/tickets/{ticket_id}", json={"priority": "High"})
    assert {t["priority"] for t in user_client.get("/tickets").json()} == {"Medium", "High"}
    assert len(calls) == 3

    user_client.delete(f"/tickets/{ticket_id}")
    assert len(user_client.get("/tickets").json()) == 1
    assert len(calls) == 4


def test_request_lifecycle_and_cache_operations_are_logged(user_client, caplog):
    response = user_client.get("/tickets")

    assert response.status_code == 200
    messages = [record.getMessage() for record in caplog.records]
    assert any("Request started: GET /tickets" in message for message in messages)
    assert any("Request completed: GET /tickets status=200" in message for message in messages)
    assert any("Ticket cache miss: key=tickets:user:" in message for message in messages)
    assert any("Ticket cache populated: key=tickets:user:" in message for message in messages)


def test_cache_is_per_user(user_client, second_user_client):
    create_ticket(user_client, title="Mine")
    assert [t["title"] for t in user_client.get("/tickets").json()] == ["Mine"]
    assert second_user_client.get("/tickets").json() == []


def test_admin_change_invalidates_owner_cache(user_client, admin_client):
    ticket_id = create_ticket(user_client).json()["id"]
    assert user_client.get("/tickets").json()[0]["status"] == "Open"
    admin_client.patch(f"/admin/tickets/{ticket_id}", json={"status": "Closed"})
    assert user_client.get("/tickets").json()[0]["status"] == "Closed"


def test_cache_entry_expires(monkeypatch):
    now = [1000.0]
    monkeypatch.setattr(cache.time, "time", lambda: now[0])
    cache.set_cached("k", [1], ttl=10)
    assert cache.get_cached("k") == [1]
    now[0] += 11
    assert cache.get_cached("k") is None


# ---------- Logging hygiene ----------

def test_logs_never_contain_passwords_or_hashes(user_client, caplog, session_factory):
    from models import User

    login(user_client, password="WrongPassword")
    with session_factory() as db:
        stored_hash = db.query(User).one().password
    text = "\n".join(r.getMessage() for r in caplog.records)
    assert USER_PASSWORD not in text
    assert "WrongPassword" not in text
    assert stored_hash not in text


def test_password_hash_helper_uses_salt():
    assert hash_password("Support@123") != hash_password("Support@123")


# ---------- Edge cases ----------

def test_duplicate_email_is_case_insensitive(client):
    register(client, email="asha@example.com")
    assert register(client, email="ASHA@Example.com").status_code == 409


def test_login_email_is_case_insensitive(client):
    register(client)
    assert login(client, email="ASHA@EXAMPLE.COM").status_code == 200


def test_login_with_malformed_email_returns_422(client):
    assert login(client, email="not-an-email").status_code == 422


def test_tampered_session_cookie_is_rejected(client):
    client.cookies.set("session", "tampered.value.signature")
    assert client.get("/tickets").status_code == 401


def test_deactivated_user_loses_existing_session(user_client, session_factory):
    from models import User

    assert user_client.get("/tickets").status_code == 200
    with session_factory() as db:
        db.query(User).filter_by(email="asha@example.com").one().is_active = False
        db.commit()
    assert user_client.get("/tickets").status_code == 401


def test_login_as_another_user_replaces_session(user_client, second_user_client):
    create_ticket(user_client, title="Asha only")
    login(user_client, email="ravi@example.com", password="Support@123")
    assert user_client.get("/tickets").json() == []


def test_ticket_title_is_trimmed_and_length_limited(user_client):
    created = create_ticket(user_client, title="  Printer jam  ").json()
    assert created["title"] == "Printer jam"
    assert create_ticket(user_client, title="x" * 201).status_code == 422


@pytest.mark.parametrize("ticket_id", [0, -1])
def test_non_positive_ticket_ids_return_404(user_client, ticket_id):
    assert user_client.get(f"/tickets/{ticket_id}").status_code == 404


def test_non_numeric_ticket_id_returns_422(user_client):
    assert user_client.get("/tickets/abc").status_code == 422


def test_empty_ticket_list_for_new_user(user_client):
    assert user_client.get("/tickets").json() == []


def test_oversized_password_is_rejected(client):
    assert register(client, password="p" * 73).status_code == 422


# ---------- Demo user seeding ----------

def test_seed_demo_users_creates_working_accounts(client, session_factory):
    import seed_demo_users

    with session_factory() as db:
        assert seed_demo_users.seed(db) == [
            ("kabir@example.com", "created"),
            ("admin@example.com", "created"),
        ]

    assert login(client, "kabir@example.com", "kabir").status_code == 200
    assert client.get("/dashboard").status_code == 200
    client.post("/logout")
    assert login(client, "admin@example.com", "admin").status_code == 200
    assert client.get("/admin/dashboard").status_code == 200


def test_seed_demo_users_is_idempotent_and_resets_passwords(client, session_factory):
    import seed_demo_users
    from models import User

    with session_factory() as db:
        seed_demo_users.seed(db)
        db.query(User).filter_by(email="kabir@example.com").one().password = hash_password("something-else")
        db.commit()
        assert seed_demo_users.seed(db) == [
            ("kabir@example.com", "updated"),
            ("admin@example.com", "updated"),
        ]
        assert db.query(User).count() == 2

    assert login(client, "kabir@example.com", "kabir").status_code == 200

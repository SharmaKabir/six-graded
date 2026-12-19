# Online Support Ticket Management System

A REST API built with FastAPI. Registered users raise and track support tickets; administrators manage all users and tickets. Authentication is session based (Starlette `SessionMiddleware`, no JWT).

## Quick start (unzip and run)

Requires Python 3.10 or newer (tested on 3.10 and 3.12). From the unzipped folder on macOS or Linux:

```bash
cd SourceCode
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

export SESSION_SECRET="$(python -c 'import secrets; print(secrets.token_urlsafe(32))')"
ADMIN_EMAIL=admin@example.com ADMIN_PASSWORD='Admin@12345' python seed_admin.py
uvicorn main:app
```

On Windows, use PowerShell:

```powershell
cd SourceCode
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
$env:SESSION_SECRET = python -c "import secrets; print(secrets.token_urlsafe(32))"
$env:ADMIN_EMAIL = "admin@example.com"
$env:ADMIN_PASSWORD = "Admin@12345"
python seed_admin.py
uvicorn main:app
```

The credentials above are examples for local evaluation only. The session secret is generated at runtime.

Then open **http://127.0.0.1:8000/docs**.

| Role | Email | Password |
| --- | --- | --- |
| Administrator (created by `seed_admin.py` above) | `admin@example.com` | `Admin@12345` |
| Normal user | register through `POST /register` | any password of 8–72 characters |

Run the tests (same terminal, server stopped): `pytest -v`

## What is in this submission

| Path | Content |
| --- | --- |
| `SourceCode/` | Complete application, `tests/` (Pytest + MagicMock), `requirements.txt` |
| `Swagger_Screenshots/Positive`, `Negative`, `Exceptions` | One screenshot per scenario (P01–P17, N01–N18, E01–E06) showing endpoint, request, response and status |
| `Pytest_Results/` | Python 3.12 output and a browser-rendered screenshot, plus `pytest_python310.txt` (83 passed on each version) |
| `Logs/application.log` | Log written by the application while the scenarios were executed |
| `Scenario_Verification_Sheet.md` | Scenario → screenshot → log entry table for every scenario |
| `scenario_results.json`, `run_swagger_scenarios.py`, `build_evidence.py` | Output and scripts of the automated browser run that produced the screenshots and sheet (not needed to run the app) |

The Swagger screenshots and logs are from actual requests driven by browser automation, not a manual session. The Pytest screenshot is a browser rendering of the actual saved test output, rather than a terminal capture.
The log also includes later automated HTTP checks of Swagger and unauthenticated dashboard access.

Git repository: https://github.com/SharmaKabir/six-graded (code and evidence commit `8702166`).

The sections below describe the application itself; the file paths refer to the contents of `SourceCode/`.

## Technologies

FastAPI · SQLite · SQLAlchemy 2 · Pydantic v2 · Starlette SessionMiddleware · bcrypt (password hashing) · built-in `logging` · in-memory dict cache with TTL · Pytest + `unittest.mock.MagicMock` · Swagger UI

## Folder structure

```
SupportTicketManagement/
├── main.py            # app, middleware, exception handlers, endpoints
├── database.py        # engine, SessionLocal, get_db
├── models.py          # User, SupportTicket
├── schemas.py         # request / response Pydantic models
├── auth.py            # password hashing, session-based auth + role dependencies
├── crud.py            # plain database functions for users and tickets
├── cache.py           # per-user ticket-list cache (TTL 60 s)
├── logging_config.py  # logs/application.log setup
├── seed_admin.py      # one-off administrator creation
├── tests/             # conftest.py, test_tickets.py, test_mocking.py
├── logs/              # application.log is written here
├── requirements.txt
└── Submission/        # Swagger screenshots, Pytest results, application log, scenario sheet
```

Run all commands below from `SourceCode/` (the folder containing `main.py`).

## Database relationship

Exactly two tables: `users` and `support_tickets`. One user has many tickets (`User.tickets` ↔ `SupportTicket.owner`, joined on `users.id` = `support_tickets.user_id`).

## Setup

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## Environment variables

| Variable | Required | Purpose |
| --- | --- | --- |
| `SESSION_SECRET` | yes | Signs the session cookie. The app refuses to start without it. |
| `DATABASE_URL` | no | Defaults to `sqlite:///support_tickets.db` next to the code. |
| `BCRYPT_ROUNDS` | no | bcrypt cost factor, default `12` (tests use `4` for speed). |
| `LOG_FILE` | no | Defaults to `logs/application.log`. |
| `ADMIN_NAME`, `ADMIN_EMAIL`, `ADMIN_PASSWORD` | only for `seed_admin.py` | Administrator credentials (password ≥ 8 chars). |

```bash
export SESSION_SECRET="$(python -c 'import secrets; print(secrets.token_urlsafe(32))')"
```

## Run

```bash
uvicorn main:app --reload
```

Swagger UI: http://127.0.0.1:8000/docs

Swagger keeps the session cookie after `POST /login` (same origin), so protected endpoints can be tried straight away. Use the browser dev tools (Application → Cookies → `session`) to confirm. Use separate browser profiles/private windows to hold a user and an admin session at the same time.

## Administrator account

Administrators cannot be created through `/register` (an unknown `role` field is rejected with 422). Create one with the seed script:

```bash
ADMIN_EMAIL=admin@example.com ADMIN_PASSWORD='adminadmin' python seed_admin.py
```

### Demo accounts (optional)

For quick manual testing, `seed_demo_users.py` loads two ready-made accounts. It can be re-run at any time; existing accounts get their password reset.

```bash
python seed_demo_users.py
```

| Role | Email | Password |
| --- | --- | --- |
| user | `kabir@example.com` | `kabir` |
| admin | `admin@example.com` | `admin` |

These passwords are intentionally short (the seed script bypasses the 8-character rule of `/register`). Use them for local demos only.

## Normal user registration

`POST /register` with `{"name": "Kabir Sharma", "email": "kabir@example.com", "password": "kabirkabir"}` (password 8–72 chars), then `POST /login`.

## Tests

```bash
pytest -v
```

Tests use an in-memory SQLite database and write logs to a temporary file, so the real database and `logs/application.log` are untouched. `tests/test_tickets.py` covers the API scenarios (P/N), caching and log hygiene; `tests/test_mocking.py` replaces the database session dependency (`get_db`) and the authenticated user (`get_current_user`) with `MagicMock`s through `app.dependency_overrides`, so no real database is involved, and covers mocked GET, 404, POST and the exception scenarios E01–E06.

## Regenerating the submission evidence (optional)

The scripts live in the original repository layout (`SupportTicketManagement/Submission/`), not in this zip layout:

```bash
pip install playwright && playwright install chromium
python Submission/run_swagger_scenarios.py   # executes P/N/E scenarios in Swagger UI; recreates the DB and log
python Submission/build_evidence.py          # pytest output + screenshot, verification sheet, log and source copy
```

Port 8000 must be free (or set `EVIDENCE_PORT`). The runner drives a real browser against the running app and records, for each scenario, the log line the app wrote.

## Exception scenarios (E01-E06) through Swagger

`FAULT=E01 python fault_injection_server.py` starts the app on port 8000 with one controlled in-process failure (E01 DB failure on create, E02 on retrieval, E03/E04 unexpected exception on update/delete, E05 MagicMock dependency raising, E06 DB session failing). The real database is never corrupted.

## Features

- Registration (email uniqueness, bcrypt hashing, role always `user`), login, logout, session validation on every protected request.
- Role-based access: `/dashboard` and `POST /tickets` for normal users; `/admin/*` for administrators; 401 when unauthenticated, 403 when not permitted.
- Ticket CRUD: `POST/GET /tickets`, `GET/PUT/PATCH/DELETE /tickets/{id}`. Ownership comes from the session, never the request body. Users cannot change `status`.
- **Cross-user policy:** a missing ticket returns 404; an existing ticket owned by someone else returns 403. Administrators may access any ticket.
- Admin: dashboard statistics, user list (no passwords), all tickets with owner information, `PATCH /admin/tickets/{id}` for status/priority.
- Caching: `GET /tickets` results are cached per user (`tickets:user:<id>`, 60 s TTL) and invalidated on create/update/delete, including admin changes to that user's tickets.
- Logging to `logs/application.log` with timestamp and level (INFO for successes/admin activity, WARNING for failed login, 401/403/404 and validation errors, ERROR for database and unexpected exceptions). Passwords, hashes and the secret are never logged; clients receive only generic 500 messages.

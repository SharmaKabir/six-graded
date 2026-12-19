"""Controlled failure injection for demonstrating exception scenarios E01-E06 through Swagger.

Usage: FAULT=E01 python fault_injection_server.py

The real database is never corrupted: faults are injected in-process by replacing a crud function
or the DB session dependency with a failing one, which is exactly what the MagicMock tests do.
"""
import os
from unittest.mock import MagicMock

import uvicorn
from fastapi import Request
from sqlalchemy.exc import OperationalError

import crud
from database import get_db
from main import app
from models import SupportTicket

FAULT = os.getenv("FAULT", "")


def _db_error(statement: str) -> OperationalError:
    return OperationalError(statement, {}, Exception("simulated database failure"))


def _fail_with(exc_factory):
    def fail(*args, **kwargs):
        raise exc_factory()

    return fail


real_get_db = get_db

if FAULT == "E01":
    crud.create_ticket = _fail_with(lambda: _db_error("INSERT INTO support_tickets"))
elif FAULT == "E02":
    crud.list_tickets_by_user = _fail_with(lambda: _db_error("SELECT FROM support_tickets"))
elif FAULT == "E03":
    crud.update_ticket = _fail_with(lambda: RuntimeError("simulated unexpected failure"))
elif FAULT == "E04":
    crud.delete_ticket = _fail_with(lambda: RuntimeError("simulated unexpected failure"))
elif FAULT == "E05":
    def mocked_session():
        # A MagicMock session that delegates to the real one, except when a ticket is looked up.
        generator = real_get_db()
        real = next(generator)
        session = MagicMock(wraps=real, name="Session")

        def get(model, ident, *args, **kwargs):
            if model is SupportTicket:
                raise ValueError("mocked dependency failure")
            return real.get(model, ident, *args, **kwargs)

        session.get.side_effect = get
        try:
            yield session
        finally:
            generator.close()

    app.dependency_overrides[get_db] = mocked_session
elif FAULT == "E06":
    def failing_db(request: Request):
        if request.url.path == "/dashboard":
            raise _db_error("SELECT 1")
        yield from real_get_db()

    app.dependency_overrides[get_db] = failing_db
else:
    raise SystemExit("Set FAULT to one of E01..E06")

if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=int(os.getenv("EVIDENCE_PORT", "8000")))

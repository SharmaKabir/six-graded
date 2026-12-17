"""Controlled failure injection for demonstrating exception scenarios E01-E06 through Swagger.

Usage: FAULT=E01 python fault_injection_server.py

The real database is never corrupted: faults are injected in-process by replacing a dependency or
repository method with a failing one, which is exactly what the MagicMock tests do.
"""
import os
from unittest.mock import MagicMock

import uvicorn
from fastapi import Request
from sqlalchemy.exc import OperationalError

import crud
from database import get_db
from main import app, get_ticket_repo

FAULT = os.getenv("FAULT", "")


def _db_error(statement: str) -> OperationalError:
    return OperationalError(statement, {}, Exception("simulated database failure"))


def _fail_with(exc_factory):
    def fail(*args, **kwargs):
        raise exc_factory()

    return fail


if FAULT == "E01":
    crud.TicketRepository.create = _fail_with(lambda: _db_error("INSERT INTO support_tickets"))
elif FAULT == "E02":
    crud.TicketRepository.list_by_user = _fail_with(lambda: _db_error("SELECT FROM support_tickets"))
elif FAULT == "E03":
    crud.TicketRepository.update = _fail_with(lambda: RuntimeError("simulated unexpected failure"))
elif FAULT == "E04":
    crud.TicketRepository.delete = _fail_with(lambda: RuntimeError("simulated unexpected failure"))
elif FAULT == "E05":
    mock_repo = MagicMock(name="TicketRepository")
    mock_repo.get.side_effect = ValueError("mocked dependency failure")
    app.dependency_overrides[get_ticket_repo] = lambda: mock_repo
elif FAULT == "E06":
    real_get_db = get_db

    def failing_db(request: Request):
        if request.url.path == "/dashboard":
            raise _db_error("SELECT 1")
        yield from real_get_db()

    app.dependency_overrides[get_db] = failing_db
else:
    raise SystemExit("Set FAULT to one of E01..E06")

if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=8000)

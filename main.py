import os
from contextlib import asynccontextmanager, contextmanager

from fastapi import Depends, FastAPI, HTTPException, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.middleware.sessions import SessionMiddleware

import cache
import crud
from auth import (
    FORBIDDEN_DETAIL,
    get_current_user,
    hash_password,
    require_admin,
    require_user,
    verify_password,
)
from database import Base, engine, get_db
from logging_config import setup_logging
from models import User
from schemas import (
    AdminDashboard,
    AdminTicketPatch,
    AdminTicketResponse,
    MessageResponse,
    TicketCreate,
    TicketPatch,
    TicketResponse,
    TicketUpdate,
    UserDashboard,
    UserLogin,
    UserMessageResponse,
    UserRegister,
    UserResponse,
)

logger = setup_logging()

SESSION_SECRET = os.getenv("SESSION_SECRET")
if not SESSION_SECRET:
    raise RuntimeError("SESSION_SECRET environment variable must be set")


@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(bind=engine)
    yield


app = FastAPI(title="Online Support Ticket Management System", lifespan=lifespan)
app.add_middleware(SessionMiddleware, secret_key=SESSION_SECRET, max_age=3600, same_site="lax")

UNEXPECTED_DETAIL = "An unexpected error occurred"


# ---------- Error handling ----------

def _client_info(request: Request) -> str:
    session = request.scope.get("session") or {}
    return f"user_id={session.get('user_id')} role={session.get('role')}"


@contextmanager
def guarded(action: str):
    """Log database/unexpected failures and convert them to safe HTTP 500 responses."""
    try:
        yield
    except HTTPException:
        raise
    except SQLAlchemyError:
        logger.error("Database operation failed while %s", action, exc_info=True)
        raise HTTPException(status.HTTP_500_INTERNAL_SERVER_ERROR, "Database operation failed")
    except Exception:
        logger.error("Unexpected exception while %s", action, exc_info=True)
        raise HTTPException(status.HTTP_500_INTERNAL_SERVER_ERROR, UNEXPECTED_DETAIL)


@app.exception_handler(RequestValidationError)
async def validation_error_handler(request: Request, exc: RequestValidationError):
    # Only locations and error types are logged; submitted values may contain passwords.
    errors = [
        {"loc": list(err["loc"]), "msg": err["msg"], "type": err["type"]} for err in exc.errors()
    ]
    fields = ", ".join(".".join(str(p) for p in e["loc"]) + f" ({e['type']})" for e in errors)
    logger.warning(
        "Invalid request data: %s %s - %s", request.method, request.url.path, fields
    )
    return JSONResponse(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, content={"detail": errors})


@app.exception_handler(StarletteHTTPException)
async def http_error_handler(request: Request, exc: StarletteHTTPException):
    where = f"{request.method} {request.url.path}"
    if exc.status_code == status.HTTP_401_UNAUTHORIZED:
        logger.warning("Unauthorized access attempt: %s - %s", where, exc.detail)
    elif exc.status_code == status.HTTP_403_FORBIDDEN:
        logger.warning("Forbidden access: %s by %s", where, _client_info(request))
    elif exc.status_code == status.HTTP_404_NOT_FOUND:
        logger.warning("%s: %s", exc.detail, where)
    elif exc.status_code < 500:
        logger.warning("HTTP %s: %s - %s", exc.status_code, where, exc.detail)
    # 5xx errors raised by `guarded` were already logged with their traceback.
    return JSONResponse(
        status_code=exc.status_code, content={"detail": exc.detail}, headers=exc.headers
    )


@app.exception_handler(SQLAlchemyError)
async def database_error_handler(request: Request, exc: SQLAlchemyError):
    logger.error(
        "Database operation failed: %s %s", request.method, request.url.path, exc_info=exc
    )
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={"detail": "Database operation failed"},
    )


@app.exception_handler(Exception)
async def unexpected_error_handler(request: Request, exc: Exception):
    logger.error(
        "Unexpected application exception: %s %s", request.method, request.url.path, exc_info=exc
    )
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, content={"detail": UNEXPECTED_DETAIL}
    )


# ---------- Dependencies ----------

def get_ticket_repo(db: Session = Depends(get_db)) -> crud.TicketRepository:
    return crud.TicketRepository(db)


def _load_ticket(ticket_id: int, repo: crud.TicketRepository, user: User):
    """Return the ticket if it exists and the caller may access it (404 then 403 policy)."""
    ticket = repo.get(ticket_id)
    if ticket is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Ticket not found")
    if user.role != "admin" and ticket.user_id != user.id:
        raise HTTPException(status.HTTP_403_FORBIDDEN, FORBIDDEN_DETAIL)
    return ticket


# ---------- Registration / authentication ----------

@app.post("/register", response_model=UserMessageResponse, status_code=status.HTTP_201_CREATED, tags=["Auth"])
def register(payload: UserRegister, db: Session = Depends(get_db)):
    with guarded("registering user"):
        if crud.get_user_by_email(db, payload.email):
            logger.warning("Registration rejected: email already registered (%s)", payload.email)
            raise HTTPException(status.HTTP_409_CONFLICT, "Email already registered")
        try:
            user = crud.create_user(db, payload.name, payload.email, hash_password(payload.password))
        except IntegrityError:
            logger.warning("Registration rejected: email already registered (%s)", payload.email)
            raise HTTPException(status.HTTP_409_CONFLICT, "Email already registered")
        logger.info("New user registered: user_id=%s email=%s", user.id, user.email)
        return {"message": "User registered successfully", "user": user}


@app.post("/login", response_model=UserMessageResponse, tags=["Auth"])
def login(payload: UserLogin, request: Request, db: Session = Depends(get_db)):
    with guarded("logging in"):
        user = crud.get_user_by_email(db, payload.email)
        if user is None or not verify_password(payload.password, user.password):
            logger.warning("Invalid login credentials: email=%s", payload.email)
            raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid email or password")
        if not user.is_active:
            logger.warning("Login rejected for inactive account: user_id=%s", user.id)
            raise HTTPException(status.HTTP_403_FORBIDDEN, "Account is inactive")

        request.session.clear()
        request.session["user_id"] = user.id
        request.session["role"] = user.role
        logger.info("User logged in successfully: user_id=%s role=%s", user.id, user.role)
        return {"message": "Login successful", "user": user}


@app.post("/logout", response_model=MessageResponse, tags=["Auth"])
def logout(request: Request):
    user_id = request.session.get("user_id")
    request.session.clear()
    logger.info("User logged out: user_id=%s", user_id)
    return {"message": "Logout successful"}


# ---------- Dashboards ----------

@app.get("/dashboard", response_model=UserDashboard, tags=["Dashboard"])
def user_dashboard(user: User = Depends(require_user), repo: crud.TicketRepository = Depends(get_ticket_repo)):
    with guarded("loading user dashboard"):
        counts = repo.status_counts(user.id)
        recent = repo.recent_by_user(user.id)
        logger.info("User dashboard accessed: user_id=%s", user.id)
        return {
            "message": f"Welcome {user.name} (ID: {user.id})",
            "user_id": user.id,
            "user_name": user.name,
            "total_tickets": sum(counts.values()),
            "open_tickets": counts.get("Open", 0),
            "in_progress_tickets": counts.get("In Progress", 0),
            "resolved_tickets": counts.get("Resolved", 0),
            "recent_tickets": recent,
        }


@app.get("/admin/dashboard", response_model=AdminDashboard, tags=["Admin"])
def admin_dashboard(
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
    repo: crud.TicketRepository = Depends(get_ticket_repo),
):
    with guarded("loading admin dashboard"):
        counts = repo.status_counts()
        logger.info("Admin dashboard accessed: admin_id=%s", admin.id)
        return {
            "total_users": crud.count_users(db),
            "total_tickets": sum(counts.values()),
            "open_tickets": counts.get("Open", 0),
            "in_progress_tickets": counts.get("In Progress", 0),
            "resolved_tickets": counts.get("Resolved", 0),
            "closed_tickets": counts.get("Closed", 0),
        }


@app.get("/admin/users", response_model=list[UserResponse], tags=["Admin"])
def admin_list_users(admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    with guarded("retrieving users"):
        users = crud.list_users(db)
        logger.info("Admin retrieved users: admin_id=%s count=%s", admin.id, len(users))
        return users


@app.get("/admin/tickets", response_model=list[AdminTicketResponse], tags=["Admin"])
def admin_list_tickets(admin: User = Depends(require_admin), repo: crud.TicketRepository = Depends(get_ticket_repo)):
    with guarded("retrieving all tickets"):
        tickets = repo.list_all()
        logger.info("Admin retrieved all tickets: admin_id=%s count=%s", admin.id, len(tickets))
        return tickets


@app.patch("/admin/tickets/{ticket_id}", response_model=TicketResponse, tags=["Admin"])
def admin_update_ticket(
    ticket_id: int,
    payload: AdminTicketPatch,
    admin: User = Depends(require_admin),
    repo: crud.TicketRepository = Depends(get_ticket_repo),
):
    with guarded("updating ticket as admin"):
        ticket = _load_ticket(ticket_id, repo, admin)
        changes = payload.model_dump(exclude_unset=True, mode="json")
        ticket = repo.update(ticket, changes)
        cache.invalidate_user_tickets(ticket.user_id)
        logger.info(
            "Administrator updated ticket: admin_id=%s ticket_id=%s changes=%s",
            admin.id, ticket.id, changes,
        )
        return ticket


# ---------- Ticket CRUD ----------

@app.post("/tickets", response_model=TicketResponse, status_code=status.HTTP_201_CREATED, tags=["Tickets"])
def create_ticket(
    payload: TicketCreate,
    user: User = Depends(require_user),
    repo: crud.TicketRepository = Depends(get_ticket_repo),
):
    with guarded("creating ticket"):
        ticket = repo.create(user.id, payload.model_dump(mode="json"))
        cache.invalidate_user_tickets(user.id)
        logger.info("Ticket created successfully: ticket_id=%s user_id=%s", ticket.id, user.id)
        return ticket


@app.get("/tickets", response_model=list[TicketResponse], tags=["Tickets"])
def list_tickets(user: User = Depends(get_current_user), repo: crud.TicketRepository = Depends(get_ticket_repo)):
    with guarded("retrieving tickets"):
        key = cache.tickets_key(user.id)
        cached = cache.get_cached(key)
        if cached is not None:
            logger.info("Tickets retrieved (cache hit): user_id=%s count=%s", user.id, len(cached))
            return cached

        tickets = repo.list_by_user(user.id)
        data = [TicketResponse.model_validate(t).model_dump(mode="json") for t in tickets]
        cache.set_cached(key, data)
        logger.info("Tickets retrieved: user_id=%s count=%s", user.id, len(data))
        return data


@app.get("/tickets/{ticket_id}", response_model=TicketResponse, tags=["Tickets"])
def get_ticket(
    ticket_id: int,
    user: User = Depends(get_current_user),
    repo: crud.TicketRepository = Depends(get_ticket_repo),
):
    with guarded("retrieving ticket"):
        ticket = _load_ticket(ticket_id, repo, user)
        logger.info("Ticket retrieved: ticket_id=%s user_id=%s", ticket.id, user.id)
        return ticket


@app.put("/tickets/{ticket_id}", response_model=TicketResponse, tags=["Tickets"])
def replace_ticket(
    ticket_id: int,
    payload: TicketUpdate,
    user: User = Depends(get_current_user),
    repo: crud.TicketRepository = Depends(get_ticket_repo),
):
    with guarded("updating ticket"):
        ticket = _load_ticket(ticket_id, repo, user)
        ticket = repo.update(ticket, payload.model_dump(mode="json"))
        cache.invalidate_user_tickets(ticket.user_id)
        logger.info("Ticket updated successfully: ticket_id=%s user_id=%s", ticket.id, user.id)
        return ticket


@app.patch("/tickets/{ticket_id}", response_model=TicketResponse, tags=["Tickets"])
def patch_ticket(
    ticket_id: int,
    payload: TicketPatch,
    user: User = Depends(get_current_user),
    repo: crud.TicketRepository = Depends(get_ticket_repo),
):
    with guarded("partially updating ticket"):
        ticket = _load_ticket(ticket_id, repo, user)
        ticket = repo.update(ticket, payload.model_dump(exclude_unset=True, mode="json"))
        cache.invalidate_user_tickets(ticket.user_id)
        logger.info("Ticket updated successfully: ticket_id=%s user_id=%s", ticket.id, user.id)
        return ticket


@app.delete("/tickets/{ticket_id}", response_model=MessageResponse, tags=["Tickets"])
def delete_ticket(
    ticket_id: int,
    user: User = Depends(get_current_user),
    repo: crud.TicketRepository = Depends(get_ticket_repo),
):
    with guarded("deleting ticket"):
        ticket = _load_ticket(ticket_id, repo, user)
        owner_id = ticket.user_id
        repo.delete(ticket)
        cache.invalidate_user_tickets(owner_id)
        logger.info("Ticket deleted: ticket_id=%s user_id=%s", ticket_id, user.id)
        return {"message": "Ticket deleted successfully"}

from sqlalchemy import func, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, joinedload

from models import SupportTicket, User


def _commit(db: Session) -> None:
    try:
        db.commit()
    except SQLAlchemyError:
        db.rollback()
        raise


# ---------- Users ----------

def get_user_by_email(db: Session, email: str) -> User | None:
    return db.scalar(select(User).where(User.email == email))


def create_user(db: Session, name: str, email: str, hashed_password: str, role: str = "user") -> User:
    user = User(name=name, email=email, password=hashed_password, role=role)
    db.add(user)
    _commit(db)
    db.refresh(user)
    return user


def list_users(db: Session) -> list[User]:
    return list(db.scalars(select(User).order_by(User.id)))


def count_users(db: Session) -> int:
    return db.scalar(select(func.count(User.id))) or 0


# ---------- Tickets ----------

def create_ticket(db: Session, user_id: int, values: dict) -> SupportTicket:
    ticket = SupportTicket(user_id=user_id, status="Open", **values)
    db.add(ticket)
    _commit(db)
    db.refresh(ticket)
    return ticket


def get_ticket(db: Session, ticket_id: int) -> SupportTicket | None:
    return db.get(SupportTicket, ticket_id)


def list_tickets_by_user(db: Session, user_id: int) -> list[SupportTicket]:
    stmt = select(SupportTicket).where(SupportTicket.user_id == user_id).order_by(SupportTicket.id)
    return list(db.scalars(stmt))


def list_all_tickets(db: Session) -> list[SupportTicket]:
    stmt = select(SupportTicket).options(joinedload(SupportTicket.owner)).order_by(SupportTicket.id)
    return list(db.scalars(stmt))


def recent_tickets_by_user(db: Session, user_id: int, limit: int = 5) -> list[SupportTicket]:
    stmt = (
        select(SupportTicket)
        .where(SupportTicket.user_id == user_id)
        .order_by(SupportTicket.created_at.desc(), SupportTicket.id.desc())
        .limit(limit)
    )
    return list(db.scalars(stmt))


def update_ticket(db: Session, ticket: SupportTicket, values: dict) -> SupportTicket:
    for field, value in values.items():
        setattr(ticket, field, value)
    _commit(db)
    db.refresh(ticket)
    return ticket


def delete_ticket(db: Session, ticket: SupportTicket) -> None:
    db.delete(ticket)
    _commit(db)


def ticket_status_counts(db: Session, user_id: int | None = None) -> dict[str, int]:
    stmt = select(SupportTicket.status, func.count(SupportTicket.id)).group_by(SupportTicket.status)
    if user_id is not None:
        stmt = stmt.where(SupportTicket.user_id == user_id)
    return {status: count for status, count in db.execute(stmt)}

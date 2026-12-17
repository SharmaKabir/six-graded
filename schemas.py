from datetime import datetime
from enum import Enum

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator, model_validator


class Category(str, Enum):
    technical = "Technical"
    billing = "Billing"
    general = "General"


class Priority(str, Enum):
    low = "Low"
    medium = "Medium"
    high = "High"


class Status(str, Enum):
    open = "Open"
    in_progress = "In Progress"
    resolved = "Resolved"
    closed = "Closed"


def _not_blank(value: str) -> str:
    value = value.strip()
    if not value:
        raise ValueError("Must not be empty")
    return value


# ---------- Users ----------

class UserRegister(BaseModel):
    # Unknown fields (e.g. "role") are rejected so nobody can self-assign admin.
    model_config = ConfigDict(extra="forbid")

    name: str = Field(max_length=100)
    email: EmailStr
    password: str = Field(min_length=8, max_length=72)

    _name_not_blank = field_validator("name")(_not_blank)

    @field_validator("email")
    @classmethod
    def normalise_email(cls, value: str) -> str:
        return value.lower()

    @field_validator("password")
    @classmethod
    def bcrypt_limit(cls, value: str) -> str:
        if len(value.encode("utf-8")) > 72:
            raise ValueError("Password must not exceed 72 bytes")
        return value


class UserLogin(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)

    @field_validator("email")
    @classmethod
    def normalise_email(cls, value: str) -> str:
        return value.lower()


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    email: EmailStr
    role: str
    is_active: bool


class MessageResponse(BaseModel):
    message: str


class UserMessageResponse(BaseModel):
    message: str
    user: UserResponse


# ---------- Tickets ----------

class TicketCreate(BaseModel):
    title: str = Field(max_length=200)
    description: str
    category: Category
    priority: Priority

    _title_not_blank = field_validator("title")(_not_blank)
    _description_not_blank = field_validator("description")(_not_blank)


class TicketUpdate(TicketCreate):
    """Full replacement (PUT): all editable fields are required."""


class TicketPatch(BaseModel):
    title: str | None = Field(default=None, max_length=200)
    description: str | None = None
    category: Category | None = None
    priority: Priority | None = None

    @model_validator(mode="after")
    def check_fields(self):
        if not self.model_fields_set:
            raise ValueError("At least one field must be provided")
        for name in self.model_fields_set:
            if getattr(self, name) is None:
                raise ValueError(f"{name} must not be null")
        if self.title is not None:
            self.title = _not_blank(self.title)
        if self.description is not None:
            self.description = _not_blank(self.description)
        return self


class AdminTicketPatch(BaseModel):
    status: Status | None = None
    priority: Priority | None = None

    @model_validator(mode="after")
    def check_fields(self):
        if not self.model_fields_set:
            raise ValueError("At least one of status or priority must be provided")
        for name in self.model_fields_set:
            if getattr(self, name) is None:
                raise ValueError(f"{name} must not be null")
        return self


class TicketResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    description: str
    category: str
    priority: str
    status: str
    user_id: int
    created_at: datetime
    updated_at: datetime


class AdminTicketResponse(TicketResponse):
    owner: UserResponse


# ---------- Dashboards ----------

class UserDashboard(BaseModel):
    message: str
    user_id: int
    user_name: str
    total_tickets: int
    open_tickets: int
    in_progress_tickets: int
    resolved_tickets: int
    recent_tickets: list[TicketResponse]


class AdminDashboard(BaseModel):
    total_users: int
    total_tickets: int
    open_tickets: int
    in_progress_tickets: int
    resolved_tickets: int
    closed_tickets: int

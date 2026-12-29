"""Account input and output."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict

from app.schemas.types import RequiredText


class TechnicianCreate(BaseModel):
    """The role and the state are not accepted: the backend sets them."""

    model_config = ConfigDict(extra="forbid")

    name: RequiredText


class AccountRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    role: str
    is_active: bool
    # Accounts without credentials, such as those of technicians, do not have one.
    username: str | None
    created_at: datetime
    updated_at: datetime

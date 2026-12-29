"""Account input and output."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, StrictBool

from app.schemas.types import RequiredText
from app.services.permissions import Role


class TechnicianCreate(BaseModel):
    """The role and the state are not accepted: the backend sets them."""

    model_config = ConfigDict(extra="forbid")

    name: RequiredText


class StateChange(BaseModel):
    model_config = ConfigDict(extra="forbid")

    is_active: StrictBool


class RoleChange(BaseModel):
    """Only between the two administrative roles."""

    model_config = ConfigDict(extra="forbid")

    role: Literal[Role.ADMINISTRATOR, Role.ADMINISTRATIVE_OPERATOR]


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

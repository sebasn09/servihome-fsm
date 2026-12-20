"""Customer input and output."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict

from app.schemas.types import OptionalText, RequiredText


class CustomerCreate(BaseModel):
    name: RequiredText
    phone: RequiredText
    email: OptionalText = None


class CustomerRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    phone: str
    email: str | None
    created_at: datetime
    updated_at: datetime

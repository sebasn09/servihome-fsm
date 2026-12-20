"""Service order input and output."""

from datetime import date, datetime, time
from typing import Annotated, Literal

from pydantic import AfterValidator, BaseModel, ConfigDict, Strict

from app.schemas.types import OptionalText, RecordId, RequiredText

ServiceCategory = Literal[
    "plumbing", "electrical", "appliance_repair", "general_maintenance", "other"
]
Priority = Literal["low", "normal", "high", "urgent"]


def _reject_blank(value: str) -> str:
    if not value.strip():
        raise ValueError("The text cannot be empty")
    return value


class OrderCreate(BaseModel):
    """Values chosen by the caller. The backend sets all the others, so they are rejected here."""

    model_config = ConfigDict(extra="forbid")

    # Strict, so that true or "1" are not read as customer 1.
    customer_id: Annotated[RecordId, Strict()]
    municipality: RequiredText
    # Kept exactly as entered, including its spaces.
    original_address: Annotated[str, AfterValidator(_reject_blank)]
    address_complement: OptionalText = None
    service_category: ServiceCategory
    description: RequiredText
    priority: Priority
    additional_notes: OptionalText = None


class OrderRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    order_number: str
    customer_id: int
    customer_name: str
    contact_phone: str
    contact_email: str | None
    municipality: str
    original_address: str
    normalized_address: str
    address_complement: str | None
    service_category: str
    description: str
    priority: str
    status: str
    technician_id: int | None
    scheduled_date: date | None
    scheduled_start_time: time | None
    estimated_duration: int | None
    additional_notes: str | None
    completion_notes: str | None
    created_at: datetime
    updated_at: datetime

"""Customer input and output."""

from datetime import datetime
from typing import Annotated

from pydantic import AfterValidator, BaseModel, ConfigDict, StringConstraints

RequiredText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]
TrimmedText = Annotated[str, StringConstraints(strip_whitespace=True)]
# Empty text becomes null, so that a missing value is always stored in the same way.
OptionalText = Annotated[TrimmedText | None, AfterValidator(lambda value: value or None)]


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

"""Error output."""

from pydantic import BaseModel


class ErrorRead(BaseModel):
    """Only a general text. It never repeats what was sent."""

    detail: str

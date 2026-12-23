"""Sign-in input and session output."""

from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

# Much longer than any valid value, which is checked later without a different response.
LoginText = Annotated[str, StringConstraints(max_length=1024)]


class Login(BaseModel):
    model_config = ConfigDict(extra="forbid")

    username: LoginText
    password: LoginText


class UserRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    username: str
    name: str


class SessionRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    user: UserRead
    expires_in: int = Field(description="Seconds until the session ends without more activity")

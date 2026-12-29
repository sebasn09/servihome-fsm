"""Dependencies shared by the endpoints."""

from typing import Annotated

from fastapi import Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.database import get_session
from app.services import auth

SessionDependency = Annotated[Session, Depends(get_session)]


def not_authenticated() -> HTTPException:
    return HTTPException(status.HTTP_401_UNAUTHORIZED, "Not authenticated")


def get_settings(request: Request) -> Settings:
    return request.app.state.settings


SettingsDependency = Annotated[Settings, Depends(get_settings)]


def get_session_token(request: Request, settings: SettingsDependency) -> str | None:
    return request.cookies.get(settings.session_cookie)


TokenDependency = Annotated[str | None, Depends(get_session_token)]


def require_user(token: TokenDependency, session: SessionDependency) -> auth.SignedInUser:
    """Reject the request without an active session. It counts as activity in the session."""
    active = auth.get_active_session(session, token) if token else None
    if active is None:
        raise not_authenticated()
    return active.user


UserDependency = Annotated[auth.SignedInUser, Depends(require_user)]

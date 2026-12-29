"""Sign-in, sign-out and session endpoints."""

from fastapi import APIRouter, HTTPException, Request, Response, status

from app.api.dependencies import (
    SessionDependency,
    SettingsDependency,
    TokenDependency,
    not_authenticated,
)
from app.schemas.auth import Login, SessionRead
from app.schemas.error import ErrorRead
from app.services import auth
from app.services.login_limits import LoginLimits, TooManyAttemptsError

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post(
    "/login",
    response_model=SessionRead,
    responses={
        status.HTTP_401_UNAUTHORIZED: {"description": "Invalid credentials"},
        status.HTTP_422_UNPROCESSABLE_CONTENT: {
            "description": "Invalid request",
            "model": ErrorRead,
        },
        status.HTTP_429_TOO_MANY_REQUESTS: {"description": "Too many attempts"},
    },
)
def sign_in(
    data: Login,
    request: Request,
    response: Response,
    session: SessionDependency,
    settings: SettingsDependency,
    previous_token: TokenDependency,
) -> auth.ActiveSession:
    """Start a session. Every reason to reject the credentials has the same response."""
    limits: LoginLimits = request.app.state.login_limits
    address = request.client.host if request.client else ""
    try:
        attempt = limits.start(auth.limited_username(data.username), address)
        token, active = auth.sign_in(
            session,
            username=data.username,
            password=data.password,
            previous_token=previous_token,
        )
    except TooManyAttemptsError as error:
        raise HTTPException(
            status.HTTP_429_TOO_MANY_REQUESTS,
            "Too many attempts",
            headers={"Retry-After": str(error.retry_after)},
        ) from None
    except auth.InvalidCredentialsError:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid credentials") from None
    limits.succeed(attempt)

    # Without a duration, the browser also deletes it when it closes. The server has the real limits.
    response.set_cookie(
        settings.session_cookie,
        token,
        path="/",
        secure=settings.is_https,
        httponly=True,
        samesite="strict",
    )
    return active


@router.get(
    "/session",
    response_model=SessionRead,
    responses={status.HTTP_401_UNAUTHORIZED: {"description": "Not authenticated"}},
)
def get_session(token: TokenDependency, session: SessionDependency) -> auth.ActiveSession:
    """Return the current session. It does not count as activity, so it does not extend it."""
    active = auth.get_active_session(session, token, is_activity=False) if token else None
    if active is None:
        raise not_authenticated()
    return active


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def sign_out(
    response: Response,
    session: SessionDependency,
    settings: SettingsDependency,
    token: TokenDependency,
) -> None:
    """End the current session. Without one, the result is the same."""
    if token:
        auth.sign_out(session, token)
    response.delete_cookie(
        settings.session_cookie,
        path="/",
        secure=settings.is_https,
        httponly=True,
        samesite="strict",
    )

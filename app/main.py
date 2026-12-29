"""Application entry point."""

import mimetypes
from collections.abc import Callable, Mapping
from pathlib import Path

from fastapi import FastAPI, Request, Response
from fastapi.exception_handlers import request_validation_exception_handler
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from app.api import auth, customers, health, orders, users
from app.core.config import Settings, load_settings
from app.core.database import DatabaseBusyError
from app.core.middleware import RequestSecurityMiddleware
from app.services.accounts import AccountConflictError, AccountNotFoundError
from app.services.auth import SessionEndedError
from app.services.login_limits import LoginLimits

STATIC_DIRECTORY = Path(__file__).resolve().parent / "static"

# Windows can be configured with another type for .js files, and browsers would not run them.
mimetypes.add_type("text/javascript", ".js")


# Errors of the account changes. Without a text, the one of the error is used.
ACCOUNT_ERRORS: Mapping[type[Exception], tuple[int, str | None]] = {
    SessionEndedError: (401, "Not authenticated"),
    AccountNotFoundError: (404, "User not found"),
    AccountConflictError: (409, None),
    DatabaseBusyError: (503, "Database busy"),
}


def create_app(settings: Settings) -> FastAPI:
    # The documentation is only for development.
    documentation = {"docs_url": None, "redoc_url": None, "openapi_url": None}
    application = FastAPI(title="ServiHome FSM", **(documentation if settings.is_https else {}))
    application.state.settings = settings
    application.state.login_limits = LoginLimits()
    application.add_middleware(RequestSecurityMiddleware, settings=settings)
    application.add_exception_handler(RequestValidationError, handle_invalid_request)
    for error, (status_code, detail) in ACCOUNT_ERRORS.items():
        application.add_exception_handler(error, respond_with(status_code, detail))
    application.include_router(health.router)
    application.include_router(auth.router)
    application.include_router(customers.router)
    application.include_router(orders.router)
    application.include_router(users.router)
    application.mount("/static", StaticFiles(directory=STATIC_DIRECTORY), name="static")
    application.add_api_route("/", get_web_interface, include_in_schema=False)
    return application


def respond_with(status_code: int, detail: str | None) -> Callable[[Request, Exception], Response]:
    """Create the function that turns an error into a response."""

    def handle(_request: Request, error: Exception) -> Response:
        return JSONResponse({"detail": detail or str(error)}, status_code)

    return handle


async def handle_invalid_request(request: Request, error: RequestValidationError) -> Response:
    """The normal response includes what was sent, which could be a password."""
    if request.url.path.startswith(("/auth/", "/users")):
        return JSONResponse({"detail": "Invalid request"}, 422)
    return await request_validation_exception_handler(request, error)


def get_web_interface() -> FileResponse:
    """Serve the administrative web interface."""
    return FileResponse(STATIC_DIRECTORY / "index.html")


app = create_app(load_settings())

"""Application entry point."""

import mimetypes
from pathlib import Path

from fastapi import FastAPI, Request, Response
from fastapi.exception_handlers import request_validation_exception_handler
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from app.api import auth, customers, health, orders, users
from app.core.config import Settings, load_settings
from app.core.middleware import RequestSecurityMiddleware
from app.services.login_limits import LoginLimits

STATIC_DIRECTORY = Path(__file__).resolve().parent / "static"

# Windows can be configured with another type for .js files, and browsers would not run them.
mimetypes.add_type("text/javascript", ".js")


def create_app(settings: Settings) -> FastAPI:
    # The documentation is only for development.
    documentation = {"docs_url": None, "redoc_url": None, "openapi_url": None}
    application = FastAPI(title="ServiHome FSM", **(documentation if settings.is_https else {}))
    application.state.settings = settings
    application.state.login_limits = LoginLimits()
    application.add_middleware(RequestSecurityMiddleware, settings=settings)
    application.add_exception_handler(RequestValidationError, handle_invalid_request)
    application.include_router(health.router)
    application.include_router(auth.router)
    application.include_router(customers.router)
    application.include_router(orders.router)
    application.include_router(users.router)
    application.mount("/static", StaticFiles(directory=STATIC_DIRECTORY), name="static")
    application.add_api_route("/", get_web_interface, include_in_schema=False)
    return application


async def handle_invalid_request(request: Request, error: RequestValidationError) -> Response:
    """The normal response includes what was sent, which could be a password."""
    if request.url.path.startswith(("/auth/", "/users")):
        return JSONResponse({"detail": "Invalid request"}, 422)
    return await request_validation_exception_handler(request, error)


def get_web_interface() -> FileResponse:
    """Serve the administrative web interface."""
    return FileResponse(STATIC_DIRECTORY / "index.html")


app = create_app(load_settings())

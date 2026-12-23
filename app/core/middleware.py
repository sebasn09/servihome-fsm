"""Checks of every request before it reaches an endpoint, and headers of every response."""

import re
from ipaddress import ip_address

from starlette.datastructures import Headers, MutableHeaders
from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.core.config import Settings

LOCAL_HOST = re.compile(r"(127\.0\.0\.1|localhost)(:[0-9]{1,5})?")
SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}
# There is no approved proxy, so nobody can be trusted to send them.
PROXY_HEADERS = {"forwarded", "x-real-ip"}
PROXY_HEADER_PREFIX = "x-forwarded-"


class RequestSecurityMiddleware:
    def __init__(self, app: ASGIApp, settings: Settings) -> None:
        self.app = app
        self.settings = settings

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        async def send_with_headers(message: Message) -> None:
            if message["type"] == "http.response.start":
                headers = MutableHeaders(scope=message)
                headers["X-Content-Type-Options"] = "nosniff"
                headers["X-Frame-Options"] = "DENY"
                # The page and its files have no data. Everything else could have it.
                if scope["path"] != "/" and not scope["path"].startswith("/static/"):
                    headers["Cache-Control"] = "no-store"
            await send(message)

        rejection = self._rejection(scope)
        if rejection is None:
            await self.app(scope, receive, send_with_headers)
        else:
            status, detail = rejection
            response = JSONResponse({"detail": detail}, status)
            await response(scope, receive, send_with_headers)

    def _rejection(self, scope: Scope) -> tuple[int, str] | None:
        """Return the status and the reason to reject a request, or None to accept it."""
        headers = Headers(scope=scope)
        if any(
            name in PROXY_HEADERS or name.startswith(PROXY_HEADER_PREFIX) for name in headers
        ):
            return 400, "Proxy headers are not accepted"

        origin = self._own_origin(scope, headers.getlist("host"))
        if origin is None:
            return 400, "Invalid host"
        if not self.settings.is_https and not _is_this_computer(scope):
            return 403, "Only available on this computer"
        # Browsers always include it in these requests, and a page cannot change it.
        if scope["method"] not in SAFE_METHODS and headers.getlist("origin") != [origin]:
            return 403, "Invalid origin"
        return None

    def _own_origin(self, scope: Scope, hosts: list[str]) -> str | None:
        """Origin of the application for this request, or None if it is for another address."""
        if len(hosts) != 1:
            return None
        origin = f"{scope['scheme']}://{hosts[0]}"
        if self.settings.is_https:
            return origin if origin == self.settings.public_origin else None
        return origin if scope["scheme"] == "http" and LOCAL_HOST.fullmatch(hosts[0]) else None


def _is_this_computer(scope: Scope) -> bool:
    client = scope.get("client")
    try:
        return client is not None and ip_address(client[0]).is_loopback
    except ValueError:
        return False

"""Settings that depend on where the application runs."""

import os
import re
from collections.abc import Mapping
from dataclasses import dataclass

PUBLIC_ORIGIN_VARIABLE = "SERVIHOME_PUBLIC_ORIGIN"
_LABEL = r"[a-z0-9]([a-z0-9-]*[a-z0-9])?"
_HTTPS_ORIGIN = re.compile(rf"https://{_LABEL}(\.{_LABEL})*(:(?P<port>[1-9][0-9]{{0,4}}))?")


@dataclass(frozen=True)
class Settings:
    """Without a public origin, the application only accepts requests from this computer."""

    # Address of the application as browsers send it, such as https://example.com
    public_origin: str | None = None

    def __post_init__(self) -> None:
        if self.public_origin is None:
            return
        match = _HTTPS_ORIGIN.fullmatch(self.public_origin)
        port = int(match["port"]) if match and match["port"] else None
        # Browsers do not include the port 443, so an origin with it would never match.
        if match is None or port == 443 or (port and port > 65535):
            raise ValueError(
                f"{PUBLIC_ORIGIN_VARIABLE} must be an address such as https://example.com, in "
                "lowercase, without a path or the port 443"
            )

    @property
    def is_https(self) -> bool:
        return self.public_origin is not None

    @property
    def session_cookie(self) -> str:
        # Browsers only accept this prefix in secure cookies of this exact host.
        return "__Host-servihome_session" if self.is_https else "servihome_session"


def load_settings(environment: Mapping[str, str] = os.environ) -> Settings:
    return Settings(public_origin=environment.get(PUBLIC_ORIGIN_VARIABLE))

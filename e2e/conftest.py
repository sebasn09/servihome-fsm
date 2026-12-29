"""Fixtures for the end-to-end tests. Each test has its own database, server and browser context."""

import os
import secrets
import shutil
import sys
import tempfile
from collections.abc import Callable, Iterator
from datetime import timedelta
from pathlib import Path
from typing import Any

import httpx
import pytest
from alembic import command
from alembic.config import Config
from playwright.sync_api import Page
from sqlalchemy.orm import Session
from support import (
    CUSTOMER,
    PHONE,
    Administrator,
    LiveServer,
    WebInterface,
    is_database_inside,
)

from app.core.database import PROJECT_ROOT, create_database_engine, get_session, sqlite_url
from app.core import security
from app.core.security import hash_token, unmatchable_hash
from app.main import app
from app.models import User, UserCredential, UserSession
from app.models.base import utc_now
from app.services import auth
from app.services.login_limits import LoginLimits

E2E_DIRECTORY = Path(__file__).resolve().parent
# Temporary files of the tests and the browser. It is deleted when Pytest ends.
TEMPORARY_FOLDER = Path(tempfile.mkdtemp(prefix=".tmp-", dir=E2E_DIRECTORY))

# Same folder as in the installation command of README.md.
os.environ["PLAYWRIGHT_BROWSERS_PATH"] = str(PROJECT_ROOT / ".venv" / "ms-playwright")


def _allow_only_test_databases(event: str, args: tuple[Any, ...]) -> None:
    """Refuse any database outside the temporary folder, such as the development one."""
    if event == "sqlite3.connect" and not is_database_inside(args[0], TEMPORARY_FOLDER):
        raise RuntimeError("The end-to-end tests can only use their own temporary databases")


# Python calls it before every sqlite3.connect() in this process. It does not notify ATTACH DATABASE,
# which must not be used here.
sys.addaudithook(_allow_only_test_databases)


def pytest_configure(config: pytest.Config) -> None:
    config.add_cleanup(lambda: shutil.rmtree(TEMPORARY_FOLDER, ignore_errors=True))
    os.environ["TMP"] = os.environ["TEMP"] = tempfile.tempdir = str(TEMPORARY_FOLDER)
    # An absolute path, because the plugin deletes this folder when the tests start.
    config.option.output = str(E2E_DIRECTORY / "test-results")


@pytest.fixture(scope="session")
def base_url() -> None:
    """Not used: each test has its own address. The one of the plugin is deprecated in Pytest."""


@pytest.fixture
def server() -> Iterator[LiveServer]:
    """Real server with its own migrated database. Both are removed when the test ends."""
    with tempfile.TemporaryDirectory(prefix="db-") as folder:
        url = sqlite_url(Path(folder) / "test.db")
        config = Config(PROJECT_ROOT / "alembic.ini")
        config.attributes["database_url"] = url
        command.upgrade(config, "head")
        engine = create_database_engine(url)

        def get_test_session() -> Iterator[Session]:
            with Session(engine) as session:
                yield session

        app.dependency_overrides[get_session] = get_test_session
        app.state.login_limits = LoginLimits()
        try:
            live_server = LiveServer(app, engine)
            try:
                yield live_server
            finally:
                live_server.stop()
        finally:
            app.dependency_overrides.pop(get_session)
            engine.dispose()


@pytest.fixture
def session_token(server: LiveServer) -> str:
    """Token of a session of a fictional administrator, who has no known password."""
    token = secrets.token_urlsafe(32)
    now = utc_now()
    with Session(server.engine) as session, session.begin():
        user = User(name="Administración Ficticia", role="administrator", is_active=True)
        password_hash = unmatchable_hash()
        session.add(UserCredential(user=user, username="test-admin", password_hash=password_hash))
        session.add(
            UserSession(
                user=user,
                token_hash=hash_token(token),
                created_at=now,
                last_activity_at=now,
                expires_at=now + timedelta(hours=12),
            )
        )
    return token


@pytest.fixture
def api(server: LiveServer, session_token: str) -> Iterator[httpx.Client]:
    """HTTP client that prepares and checks data through the real API."""
    cookies = {"servihome_session": session_token}
    with httpx.Client(
        base_url=server.url, headers={"Origin": server.url}, cookies=cookies
    ) as client:
        yield client


@pytest.fixture
def add_customer(api: httpx.Client) -> Callable[..., str]:
    """Register a customer, and return the text of its option in the order form."""

    def add(name: str, phone: str, email: str | None = None) -> str:
        response = api.post("/customers", json={"name": name, "phone": phone, "email": email})
        response.raise_for_status()
        return f"{name} · {phone} · N.º {response.json()['id']}"

    return add


@pytest.fixture
def customer(add_customer: Callable[..., str]) -> None:
    """Fictional customer that must not be visible without a session."""
    add_customer(CUSTOMER, PHONE)


@pytest.fixture
def add_technician(api: httpx.Client) -> Callable[[str], int]:
    """Create a technician through the real API, and return the ID."""

    def add(name: str) -> int:
        response = api.post("/users", json={"name": name})
        response.raise_for_status()
        return response.json()["id"]

    return add


@pytest.fixture
def administrator(server: LiveServer, monkeypatch: pytest.MonkeyPatch) -> Administrator:
    """Fictional administrator with a random password, hashed with little memory."""
    parameters = (2**4, 8, 1)
    monkeypatch.setattr(security, "SCRYPT_PARAMETERS", parameters)
    monkeypatch.setattr(security, "SUPPORTED_PARAMETERS", (parameters,))
    account = Administrator("Ana Ficticia", "ana.ficticia", secrets.token_urlsafe(20))
    with Session(server.engine) as session:
        auth.create_administrator(
            session, name=account.name, username=account.username, password=account.password
        )
    return account


@pytest.fixture
def operator(server: LiveServer) -> Administrator:
    """Account of a fictional operator, created like the local command does."""
    account = Administrator("Olga Ficticia", "olga.ficticia", secrets.token_urlsafe(20))
    with Session(server.engine) as session:
        auth.create_operator(
            session, name=account.name, username=account.username, password=account.password
        )
    return account


@pytest.fixture
def guest(server: LiveServer, page: Page) -> Iterator[WebInterface]:
    """The page, without a session. Script errors and requests to other addresses fail the test."""
    interface = WebInterface(page, server.url)
    yield interface
    assert interface.script_errors == []
    others = [r.url for r in interface.requests if not r.url.startswith(f"{server.url}/")]
    assert others == []


@pytest.fixture
def web(guest: WebInterface, session_token: str) -> WebInterface:
    """The page, with the session of a fictional administrator."""
    guest.page.context.add_cookies(
        [
            {
                "name": "servihome_session",
                "value": session_token,
                "url": guest.url,
                "httpOnly": True,
                "sameSite": "Strict",
            }
        ]
    )
    return guest

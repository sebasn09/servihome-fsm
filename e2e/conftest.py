"""Fixtures for the end-to-end tests. Each test has its own database, server and browser context."""

import os
import shutil
import sys
import tempfile
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any

import httpx
import pytest
from alembic import command
from alembic.config import Config
from playwright.sync_api import Page
from sqlalchemy.orm import Session
from support import LiveServer, WebInterface, is_database_inside

from app.core.database import PROJECT_ROOT, create_database_engine, get_session, sqlite_url
from app.main import app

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
def api(server: LiveServer) -> Iterator[httpx.Client]:
    """HTTP client that prepares and checks data through the real API."""
    with httpx.Client(base_url=server.url) as client:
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
def web(server: LiveServer, page: Page) -> Iterator[WebInterface]:
    """The page. The test fails if it has a script error or uses another address."""
    interface = WebInterface(page, server.url)
    yield interface
    assert interface.script_errors == []
    others = [r.url for r in interface.requests if not r.url.startswith(f"{server.url}/")]
    assert others == []

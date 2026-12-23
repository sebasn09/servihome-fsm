"""Shared fixtures. Every database test uses its own temporary SQLite file."""

import secrets
import tempfile
from collections.abc import AsyncIterator, Iterator
from datetime import timedelta
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from httpx import ASGITransport, AsyncClient
from sqlalchemy import Engine
from sqlalchemy.orm import Session

from app.core import security
from app.core.database import PROJECT_ROOT, create_database_engine, get_session, sqlite_url
from app.core.security import hash_token, unmatchable_hash
from app.main import app
from app.models import User, UserCredential, UserSession
from app.models.base import utc_now
from app.services.login_limits import LoginLimits

ORIGIN = "http://127.0.0.1:8000"


@pytest.fixture
def database_path() -> Iterator[Path]:
    """Path of an isolated database. Its folder is inside the repository and is deleted afterwards."""
    with tempfile.TemporaryDirectory(prefix=".tmp-db-", dir=PROJECT_ROOT / "tests") as folder:
        yield Path(folder) / "test.db"


@pytest.fixture
def alembic_config(database_path: Path) -> Config:
    """Alembic configuration that targets the isolated database."""
    config = Config(PROJECT_ROOT / "alembic.ini")
    config.attributes["database_url"] = sqlite_url(database_path)
    return config


@pytest.fixture
def empty_engine(database_path: Path) -> Iterator[Engine]:
    """Engine for an isolated database without tables."""
    engine = create_database_engine(sqlite_url(database_path))
    yield engine
    engine.dispose()


@pytest.fixture
def engine(empty_engine: Engine, alembic_config: Config) -> Engine:
    """Engine for an isolated database with every migration applied."""
    command.upgrade(alembic_config, "head")
    return empty_engine


@pytest.fixture
def fast_hashing(monkeypatch: pytest.MonkeyPatch) -> None:
    """Use little memory in the tests that do not depend on the real parameters."""
    parameters = (2**4, 8, 1)
    monkeypatch.setattr(security, "SCRYPT_PARAMETERS", parameters)
    monkeypatch.setattr(security, "SUPPORTED_PARAMETERS", (parameters,))


@pytest.fixture
def anyio_backend() -> str:
    """Run the asynchronous tests with asyncio."""
    return "asyncio"


@pytest.fixture
async def anonymous_client(engine: Engine) -> AsyncIterator[AsyncClient]:
    """HTTP client that calls the application directly, using the isolated database."""

    def get_test_session() -> Iterator[Session]:
        with Session(engine) as session:
            yield session

    app.dependency_overrides[get_session] = get_test_session
    app.state.login_limits = LoginLimits()
    try:
        async with AsyncClient(
            transport=ASGITransport(app=app), base_url=ORIGIN, headers={"Origin": ORIGIN}
        ) as test_client:
            yield test_client
    finally:
        app.dependency_overrides.pop(get_session)


@pytest.fixture
def client(anonymous_client: AsyncClient, engine: Engine) -> AsyncClient:
    """The same client, with the session of a fictional administrator without a known password."""
    token = secrets.token_urlsafe(32)
    now = utc_now()
    with Session(engine) as session, session.begin():
        user = User(name="Fictional Administrator", role="administrator", is_active=True)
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
    anonymous_client.cookies.set("servihome_session", token)
    return anonymous_client

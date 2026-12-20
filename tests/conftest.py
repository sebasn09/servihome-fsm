"""Shared fixtures. Every database test uses its own temporary SQLite file."""

import tempfile
from collections.abc import AsyncIterator, Iterator
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from httpx import ASGITransport, AsyncClient
from sqlalchemy import Engine
from sqlalchemy.orm import Session

from app.core.database import PROJECT_ROOT, create_database_engine, get_session, sqlite_url
from app.main import app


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
def anyio_backend() -> str:
    """Run the asynchronous tests with asyncio."""
    return "asyncio"


@pytest.fixture
async def client(engine: Engine) -> AsyncIterator[AsyncClient]:
    """HTTP client that calls the application directly, using the isolated database."""

    def get_test_session() -> Iterator[Session]:
        with Session(engine) as session:
            yield session

    app.dependency_overrides[get_session] = get_test_session
    try:
        async with AsyncClient(
            transport=ASGITransport(app=app), base_url="http://test"
        ) as test_client:
            yield test_client
    finally:
        app.dependency_overrides.pop(get_session)

"""Shared fixtures. Every database test uses its own temporary SQLite file."""

import tempfile
from collections.abc import Iterator
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import Engine

from app.core.database import PROJECT_ROOT, create_database_engine, sqlite_url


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

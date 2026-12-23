"""Database engine and session management."""

from collections.abc import Iterator
from pathlib import Path
from typing import Any

from sqlalchemy import URL, Engine, create_engine, event
from sqlalchemy.orm import Session, sessionmaker

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEVELOPMENT_DATABASE = PROJECT_ROOT / "servihome.db"


def sqlite_url(path: Path) -> URL:
    """Build the URL of a SQLite database file."""
    return URL.create("sqlite", database=str(path))


def create_database_engine(url: URL) -> Engine:
    """Create a SQLite engine that enforces foreign keys on every connection."""
    # Without the values in the errors, the log cannot include password or session hashes.
    new_engine = create_engine(url, hide_parameters=True)
    event.listen(new_engine, "connect", _enable_foreign_keys)
    return new_engine


def _enable_foreign_keys(dbapi_connection: Any, _connection_record: Any) -> None:
    # SQLite ignores foreign keys unless each connection enables them.
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA foreign_keys = ON")
    cursor.close()


engine = create_database_engine(sqlite_url(DEVELOPMENT_DATABASE))
SessionLocal = sessionmaker(bind=engine)


def get_session() -> Iterator[Session]:
    """Provide a session and close it afterwards. The caller commits its changes."""
    with SessionLocal() as session:
        yield session

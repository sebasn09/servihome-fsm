"""Database engine and session management."""

import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

from sqlalchemy import URL, Engine, create_engine, event, text
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session, sessionmaker

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEVELOPMENT_DATABASE = PROJECT_ROOT / "servihome.db"


def sqlite_url(path: Path) -> URL:
    """Build the URL of a SQLite database file."""
    return URL.create("sqlite", database=str(path))


class DatabaseBusyError(Exception):
    """Another operation prevented the write. Nothing was saved, and it can be tried again."""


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


@contextmanager
def write_transaction(session: Session) -> Iterator[None]:
    """Transaction that no other write can interrupt. It saves everything at the end, or nothing.

    A normal transaction only locks the database at its first write, so what was read before could
    have changed. This one locks it from the start. Other writes wait for about five seconds, and
    reads continue. Do not make slow calculations inside it.
    """
    try:
        with session.begin():
            session.execute(text("BEGIN IMMEDIATE"))
            yield
    except OperationalError as error:
        # The first byte is the general code, so this includes every type of SQLITE_BUSY. Here it means
        # that the wait for the lock ended, because the lock is requested before reading. Other types
        # fail without waiting. Any other error, such as a missing table, is not changed.
        if getattr(error.orig, "sqlite_errorcode", 0) & 0xFF == sqlite3.SQLITE_BUSY:
            raise DatabaseBusyError from error
        raise

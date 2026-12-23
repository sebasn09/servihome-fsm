"""Checks of the test environment itself. They do not use the browser.

They never try to open the development database: a disposable file takes its place.
"""

import asyncio
import contextlib
import os
import socket
import sqlite3
import tempfile
import threading
from collections.abc import AsyncIterator, Awaitable, Callable, Iterator
from pathlib import Path

import httpx
import pytest
import support
from fastapi import FastAPI
from sqlalchemy import NullPool, create_engine
from support import LiveServer, is_database_inside

from app.core.database import DEVELOPMENT_DATABASE

REFUSED = "can only use their own temporary databases"


@pytest.fixture
def outside_database() -> Iterator[Path]:
    """Disposable database outside the folder that the tests can use."""
    with tempfile.TemporaryDirectory(prefix=".tmp-outside-", dir=Path(__file__).parent) as folder:
        path = Path(folder).resolve() / "protected.db"
        path.touch()
        yield path


def can_listen(port: int) -> bool:
    """Whether a port is free."""
    with socket.socket() as other_socket:
        try:
            other_socket.bind(("127.0.0.1", port))
        except OSError:
            return False
    return True


def test_development_database_is_not_allowed() -> None:
    """TC-E2E-16: the development database is outside the only folder that is allowed."""
    assert not is_database_inside(DEVELOPMENT_DATABASE, Path(tempfile.gettempdir()))


@pytest.mark.parametrize(
    "name",
    [
        pytest.param(lambda path: path, id="path"),
        pytest.param(lambda path: str(path), id="absolute"),
        pytest.param(lambda path: str(path).upper(), id="uppercase"),
        pytest.param(lambda path: os.path.relpath(path), id="relative"),
        pytest.param(lambda path: os.fsencode(path), id="bytes"),
        pytest.param(lambda path: rf"\\?\{path}", id="extended"),
        pytest.param(lambda path: path.as_uri(), id="uri"),
        pytest.param(lambda path: f"{path.as_uri()}?mode=ro", id="uri-read-only"),
        pytest.param(lambda path: path.as_uri().replace("prot", "%70rot"), id="uri-encoded"),
        pytest.param(lambda path: f"file://localhost/{path.as_posix()}", id="uri-localhost"),
        pytest.param(lambda path: f"file:{path.as_posix()}", id="uri-without-slashes"),
        pytest.param(lambda path: f"file:{Path(os.path.relpath(path)).as_posix()}", id="uri-relative"),
    ],
)
def test_other_databases_are_refused(
    outside_database: Path, name: Callable[[Path], str | bytes | Path]
) -> None:
    """TC-E2E-18: a database outside the temporary folder is refused, however it is written."""
    database = name(outside_database)
    is_uri = str(database).startswith("file:")

    with pytest.raises(RuntimeError, match=REFUSED):
        sqlite3.connect(database, uri=is_uri).close()


def test_uri_is_refused_from_the_temporary_folder(
    outside_database: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """TC-E2E-19: the current folder does not make an address look like an allowed path."""
    monkeypatch.chdir(tempfile.gettempdir())

    with pytest.raises(RuntimeError, match=REFUSED):
        sqlite3.connect(outside_database.as_uri(), uri=True).close()


def test_sqlalchemy_uri_is_refused(outside_database: Path) -> None:
    """TC-E2E-20: SQLAlchemy addresses are also refused."""
    address = f"sqlite:///file:{outside_database.as_posix()}?uri=true"
    engine = create_engine(address, poolclass=NullPool)

    with pytest.raises(RuntimeError, match=REFUSED):
        engine.connect().close()


def test_server_is_isolated_and_stops(server: LiveServer, api: httpx.Client) -> None:
    """TC-E2E-17: the server starts with an empty database, and frees its port when it stops."""
    assert api.get("/customers").json() == []
    assert api.get("/orders").json() == []
    assert not can_listen(server.port)

    server.stop()

    assert can_listen(server.port)


async def fail() -> None:
    raise ValueError("Simulated failure")


async def never_end() -> None:
    await asyncio.Event().wait()


@pytest.mark.parametrize("startup", [fail, never_end])
def test_failed_start_leaves_no_thread(
    monkeypatch: pytest.MonkeyPatch, startup: Callable[[], Awaitable[None]]
) -> None:
    """TC-E2E-21: a server that fails, or does not start in time, does not keep running."""

    @contextlib.asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        await startup()
        yield

    monkeypatch.setattr(support, "TIMEOUT", 1)
    threads = threading.enumerate()

    with pytest.raises(RuntimeError, match="The server did not start"):
        LiveServer(FastAPI(lifespan=lifespan))

    assert threading.enumerate() == threads


def test_failure_after_opening_the_port_frees_it(monkeypatch: pytest.MonkeyPatch) -> None:
    """TC-E2E-22: the port is also freed if the initialization fails after opening it."""
    ports: list[int] = []
    wait_until_started = LiveServer._wait_until_started

    def fail_after_start(server: LiveServer) -> None:
        wait_until_started(server)
        ports.append(server._server.servers[0].sockets[0].getsockname()[1])
        assert not can_listen(ports[0])
        raise RuntimeError("Simulated failure")

    monkeypatch.setattr(LiveServer, "_wait_until_started", fail_after_start)
    threads = threading.enumerate()

    with pytest.raises(RuntimeError, match="Simulated failure"):
        LiveServer(FastAPI())

    assert threading.enumerate() == threads
    assert can_listen(ports[0])

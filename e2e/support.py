"""Real server and page helpers for the end-to-end tests."""

import asyncio
import contextlib
import json
import os
import re
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import timedelta
from pathlib import Path
from threading import Thread

import uvicorn
from fastapi import FastAPI
from playwright.sync_api import Locator, Page, Request, Route, expect
from sqlalchemy import Engine, select, update
from sqlalchemy.orm import Session

from app.models import AccountEvent, User, UserCredential, UserSession
from app.models.base import utc_now

TIMEOUT = 10

# Fictional customer of the authentication tests, and the messages of the interface.
CUSTOMER = "Beatriz Inventada"
PHONE = "000-7777"
ENDED = "La sesión terminó. Inicie sesión de nuevo para continuar."
SIGNED_OUT = "La sesión se cerró correctamente."


def is_database_inside(database: str | bytes | os.PathLike[str], folder: Path) -> bool:
    """Whether a name given to SQLite is a normal path inside a folder.

    Addresses that start with "file:" are never accepted, because they can refer to any file.
    """
    name = os.fsdecode(database)
    return not name.lower().startswith("file:") and Path(name).resolve().is_relative_to(folder)


@dataclass(frozen=True)
class Administrator:
    name: str
    username: str
    password: str = field(repr=False)


class LiveServer:
    """Uvicorn in another thread, on a free port of this computer.

    If it does not start in time, its thread and port are released before the error is raised.
    """

    def __init__(self, app: FastAPI, engine: Engine | None = None) -> None:
        self.engine = engine
        self._server = uvicorn.Server(
            uvicorn.Config(app, host="127.0.0.1", port=0, log_level="warning")
        )
        self._cancel: Callable[[], object] = lambda: None
        self._thread = Thread(target=self._run, name="LiveServer", daemon=True)
        self._thread.start()
        try:
            self._wait_until_started()
            self.port: int = self._server.servers[0].sockets[0].getsockname()[1]
        except BaseException:
            self._abort()
            raise
        self.url = f"http://127.0.0.1:{self.port}"

    def _run(self) -> None:
        # Uvicorn uses SystemExit when it cannot start, and writes the reason to the log.
        with contextlib.suppress(asyncio.CancelledError, SystemExit):
            asyncio.run(self._serve(), loop_factory=self._server.config.get_loop_factory())

    async def _serve(self) -> None:
        loop, task = asyncio.get_running_loop(), asyncio.current_task()
        assert task is not None
        self._cancel = lambda: loop.call_soon_threadsafe(task.cancel)
        try:
            await self._server.serve()
        finally:
            # Uvicorn does not close its port when it is canceled.
            for listener in getattr(self._server, "servers", []):
                listener.close()

    def _wait_until_started(self) -> None:
        deadline = time.monotonic() + TIMEOUT
        while not self._server.started:
            if not self._thread.is_alive() or time.monotonic() > deadline:
                raise RuntimeError("The server did not start")
            time.sleep(0.01)

    def _abort(self) -> None:
        """Cancel the server at any point, even while it is starting."""
        self._server.should_exit = True
        # The loop is already closed if the server has just finished.
        with contextlib.suppress(RuntimeError):
            self._cancel()
        self._thread.join(TIMEOUT)
        if self._thread.is_alive():
            raise RuntimeError("The thread of the server could not be stopped")

    def stop(self) -> None:
        """Stop the server and wait until it has finished. It can be called more than once."""
        self._server.should_exit = True
        self._thread.join(TIMEOUT)
        if self._thread.is_alive():
            self._abort()
            raise RuntimeError("The server did not stop in time, and was canceled")


class WebInterface:
    """The page of one test, with the requests and errors that it produces."""

    def __init__(self, page: Page, url: str) -> None:
        self.page = page
        self.url = url
        self.requests: list[Request] = []
        self.script_errors: list[str] = []
        page.on("request", self.requests.append)
        page.on("pageerror", lambda error: self.script_errors.append(str(error)))

    def open(self, view: str = "") -> None:
        self.page.goto(f"{self.url}/{view}")

    @property
    def panel(self) -> Locator:
        return self.page.get_by_role("complementary")

    def button(self, name: str) -> Locator:
        return self.page.get_by_role("button", name=name)

    def field(self, label: str) -> Locator:
        return self.panel.get_by_label(label, exact=True)

    def row(self, text: str) -> Locator:
        return self.page.get_by_role("row").filter(has_text=text)

    def detail(self, name: str) -> Locator:
        """Value next to a name in the detail panel."""
        term = self.panel.get_by_role("term").filter(has_text=re.compile(f"^{re.escape(name)}$"))
        return term.locator("xpath=following-sibling::dd[1]")

    def heading(self, name: str) -> Locator:
        return self.page.get_by_role("heading", name=name, exact=True)

    def sign_in(self, username: str, password: str) -> None:
        self.page.get_by_label("Usuario", exact=True).fill(username)
        self.page.get_by_label("Contraseña").fill(password)
        self.button("Iniciar sesión").click()

    def registrations(self) -> int:
        """Number of POST requests sent by the page."""
        return sum(request.method == "POST" for request in self.requests)

    def changes(self) -> list[str]:
        """Path of each account change sent by the page."""
        return [
            request.url.removeprefix(self.url)
            for request in self.requests
            if request.method == "PUT"
        ]

    def fill_customer(self, name: str, phone: str, email: str = "") -> None:
        self.field("Nombre").fill(name)
        self.field("Teléfono").fill(phone)
        self.field("Correo (opcional)").fill(email)

    def fill_order(self, customer: str) -> None:
        """Fill the eight fields. The customer is the complete text of its option."""
        self.field("Cliente").select_option(label=customer)
        self.field("Municipio").fill("Municipio Ficticio")
        self.field("Dirección").fill("  Calle  0 # 0-00 ")
        self.field("Complemento (opcional)").fill("Apto 000")
        self.field("Categoría").select_option("Plomería")
        self.field("Prioridad").select_option("Alta")
        self.field("Descripción").fill("Fuga ficticia")
        self.field("Notas adicionales (opcional)").fill("Nota ficticia")


def find_account(server: LiveServer, name: str) -> User:
    """The only account with that name, read directly from the database of the test."""
    with Session(server.engine) as session:
        return session.scalars(select(User).where(User.name == name)).one()


def account_events(server: LiveServer, name: str) -> list[tuple[str | None, str]]:
    """Username of the actor and action of each audit record of an account."""
    with Session(server.engine) as session:
        query = (
            select(UserCredential.username, AccountEvent.action)
            .select_from(AccountEvent)
            .join(User, User.id == AccountEvent.account_id)
            .outerjoin(UserCredential, UserCredential.user_id == AccountEvent.actor_id)
            .where(User.name == name)
            .order_by(AccountEvent.id)
        )
        return [(username, action) for username, action in session.execute(query)]


def count_sessions(server: LiveServer) -> int:
    with Session(server.engine) as session:
        return len(session.scalars(select(UserSession)).all())


def end_sessions(server: LiveServer) -> None:
    """End every session in the server, as if 12 hours had passed."""
    with Session(server.engine) as session, session.begin():
        session.execute(update(UserSession).values(expires_at=utc_now() - timedelta(seconds=1)))


def wait_for_request(page: Page, held: list[Route]) -> Route:
    """Wait until a route handler keeps its first request in the list, and return it.

    The page can show that it is working before it sends the request. The handler only runs while
    Playwright processes events, so the condition is checked in short intervals, with a time limit.
    """
    deadline = time.monotonic() + TIMEOUT
    while not held:
        assert time.monotonic() < deadline, "The page did not send the expected request"
        page.wait_for_timeout(20)
    return held[0]


def requested(web: WebInterface, *paths: str) -> list[str]:
    """Requests of the page to those paths of the API."""
    urls = [request.url.removeprefix(web.url).split("?")[0] for request in web.requests]
    return [url for url in urls if url.startswith(paths)]


def expect_no_data(page: Page) -> None:
    """The data is not in the page, not even hidden. The views and the navigation are not shown."""
    expect(page.get_by_role("navigation")).to_have_count(0)
    expect(page.locator(".view:visible")).to_have_count(0)
    content = page.content()
    assert CUSTOMER not in content
    assert PHONE not in content


def open_customer(web: WebInterface) -> None:
    """Show the fictional customer in the list and in the panel."""
    web.open("#clientes")
    web.button(CUSTOMER).click()
    expect(web.detail("Teléfono")).to_have_text(PHONE)


def read_storage(page: Page) -> dict[str, str]:
    """Everything that scripts can read in the browser storage. No cookie can be read."""
    script = "JSON.stringify([{...localStorage}, {...sessionStorage}, document.cookie])"
    local, session, cookie = json.loads(page.evaluate(script))
    assert cookie == ""
    return local | session

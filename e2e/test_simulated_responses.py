"""Tests with HTTP responses or browser events that are simulated or delayed.

They check how the interface reacts to situations that the real server does not produce on demand.
They do not show that the server or the browser behave in that way.
"""

import re
from collections.abc import Callable, Iterator
from threading import Event
from typing import Any

import httpx
import pytest
from playwright.sync_api import Route, expect
from support import (
    CUSTOMER,
    PHONE,
    SIGNED_OUT,
    Administrator,
    LiveServer,
    WebInterface,
    count_sessions,
    end_sessions,
    expect_no_data,
    open_customer,
    read_storage,
    requested,
    wait_for_request,
)

from app.services import auth, permissions

pytestmark = pytest.mark.simulated

FAILED = "No se pudo confirmar el cierre de sesión. Inténtelo de nuevo."

# Keeps the responses with data until release() is called, even if the page cancels the requests. It is
# the worst case: the data always arrives after the session has ended.
HOLD_RESPONSES = """
  const original = window.fetch;
  const released = new Promise((resolve) => { window.release = resolve; });
  window.arrived = new Promise((resolve) => { window.arrive = resolve; });
  window.held = 0;
  window.fetch = async (path, options = {}) => {
    if (!window.holding || !String(path).startsWith("/customers")) {
      return original(path, options);
    }
    const { signal, ...others } = options;
    const response = await original(path, others);
    window.held += 1;
    window.arrive();
    await released;
    return response;
  };
"""


def simulate_registration(web: WebInterface, path: str, status: int, body: Any) -> None:
    """Answer the POST requests to a path without sending them to the server."""

    def respond(route: Route) -> None:
        if route.request.method == "POST":
            route.fulfill(status=status, json=body)
        else:
            route.fallback()

    web.page.route(f"{web.url}{path}", respond)


def rejected(field: str, error_type: str) -> dict[str, Any]:
    return {"detail": [{"loc": ["body", field], "type": error_type, "msg": "Simulated"}]}


def test_old_search_is_ignored(web: WebInterface, add_customer: Callable[..., str]) -> None:
    """TC-E2E-05: a delayed response does not replace the result of a newer search."""
    add_customer("Ana Ficticia", "000-0001")
    add_customer("Luis Inventado", "000-0002")
    delayed: list[Route] = []
    old_search = re.compile(r"/customers\?search=ana$")
    web.page.route(old_search, delayed.append)
    web.open("#clientes")
    search = web.page.get_by_role("searchbox")

    search.fill("ana")
    old_request = wait_for_request(web.page, delayed)
    search.fill("luis")
    expect(web.row("Luis Inventado")).to_be_visible()
    expect(web.row("Ana Ficticia")).to_have_count(0)

    old_request.fulfill(
        json=[{"id": 1, "name": "Ana Ficticia", "phone": "000-0001", "email": None}]
    )
    # A complete request after the old response gives the page time to process it.
    web.page.evaluate("fetch('/health').then((response) => response.json())")
    expect(web.row("Luis Inventado")).to_be_visible()
    expect(web.row("Ana Ficticia")).to_have_count(0)


@pytest.mark.parametrize(
    ("status", "body", "message", "phone_error"),
    [
        pytest.param(
            422,
            rejected("phone", "string_too_short"),
            "Algunos datos no son válidos. Revise el formulario.",
            "Este campo es obligatorio.",
            id="422",
        ),
        pytest.param(
            500,
            {"detail": "Simulated"},
            "Ocurrió un error inesperado en el servidor (código 500). Revise la lista antes de "
            "intentarlo de nuevo, porque el registro pudo haberse guardado.",
            "",
            id="500",
        ),
    ],
)
def test_rejected_customer(
    web: WebInterface, status: int, body: Any, message: str, phone_error: str
) -> None:
    """TC-E2E-11: the error is explained, the values are kept, and nothing is retried."""
    simulate_registration(web, "/customers", status, body)
    web.open("#clientes")
    web.button("Nuevo cliente").click()
    web.fill_customer("Ana Ficticia", "000-0001", "ana@example.com")
    web.button("Registrar cliente").click()

    expect(web.panel.get_by_role("alert")).to_have_text(message)
    expect(web.field("Teléfono")).to_have_accessible_description(phone_error)
    expect(web.field("Nombre")).to_have_value("Ana Ficticia")
    expect(web.field("Teléfono")).to_have_value("000-0001")
    expect(web.field("Correo (opcional)")).to_have_value("ana@example.com")
    expect(web.button("Registrar cliente")).to_be_enabled()
    assert web.registrations() == 1


def test_rejected_order(web: WebInterface, add_customer: Callable[..., str]) -> None:
    """TC-E2E-11: a rejected order keeps its values, and identifies the field."""
    customer = add_customer("Ana Ficticia", "000-0001")
    simulate_registration(web, "/orders", 422, rejected("priority", "literal_error"))
    web.open("#ordenes")
    web.button("Nueva orden").click()
    web.fill_order(customer)
    web.button("Crear orden").click()

    expect(web.field("Prioridad")).to_have_accessible_description("Revise este valor.")
    expect(web.field("Prioridad")).to_be_focused()
    expect(web.field("Cliente")).to_have_value("1")
    expect(web.field("Descripción")).to_have_value("Fuga ficticia")
    assert web.registrations() == 1


def test_repeated_submission(web: WebInterface, api: httpx.Client) -> None:
    """TC-E2E-13: while a request is pending, another submission does nothing."""
    delayed: list[Route] = []

    def delay_registration(route: Route) -> None:
        if route.request.method == "POST":
            delayed.append(route)
        else:
            route.fallback()

    web.page.route(f"{web.url}/customers", delay_registration)
    web.open("#clientes")
    web.button("Nuevo cliente").click()
    web.fill_customer("Ana Ficticia", "000-0001")
    form = web.panel.locator("form")
    web.button("Registrar cliente").click()

    expect(web.button("Registrando…")).to_be_disabled()
    expect(web.button("Cancelar")).to_be_disabled()
    registration = wait_for_request(web.page, delayed)
    form.evaluate("(form) => form.requestSubmit()")
    # The request is only delayed: the real server receives it now.
    registration.continue_()

    expect(web.panel.get_by_role("status")).to_have_text("El cliente se registró correctamente.")
    expect(web.row("Ana Ficticia")).to_have_count(1)
    assert web.registrations() == 1
    assert len(api.get("/customers").json()) == 1


def test_expiry_without_a_server(web: WebInterface, customer: None) -> None:
    """TC-E2E-32: if the server cannot confirm the session when it should end, the data is removed."""
    web.page.clock.install()
    open_customer(web)
    web.page.route("**/auth/session", lambda route: route.abort())

    web.page.clock.fast_forward("30:00")

    expect(web.heading("No se pudo comprobar la sesión")).to_be_focused()
    expect_no_data(web.page)
    web.page.unroute("**/auth/session")
    web.button("Reintentar").click()
    expect(web.row(CUSTOMER)).to_be_visible()


@pytest.mark.parametrize("status", [None, 500])
def test_failed_check(web: WebInterface, customer: None, status: int | None) -> None:
    """TC-E2E-33: without a clear answer about the session, no data is requested."""
    web.page.route(
        "**/auth/session",
        lambda route: route.fulfill(status=status, json={}) if status else route.abort(),
    )
    web.open("#clientes")

    expect(web.heading("No se pudo comprobar la sesión")).to_be_visible()
    expect(web.page.get_by_role("alert")).to_be_visible()
    expect(web.page.get_by_role("navigation")).to_have_count(0)
    assert requested(web, "/customers", "/orders") == []


@pytest.mark.parametrize("status", [None, 403, 500])
def test_failed_sign_out(
    web: WebInterface, server: LiveServer, customer: None, status: int | None
) -> None:
    """TC-E2E-35: if signing out fails, every tab stays locked, also after reloading or in new tabs.

    The request never reaches the server, so the session really continues there.
    """
    context = web.page.context
    context.route(
        "**/auth/logout",
        lambda route: route.fulfill(status=status, json={}) if status else route.abort(),
    )
    open_customer(web)
    other = WebInterface(context.new_page(), web.url)
    open_customer(other)

    web.button("Cerrar sesión").click()

    expect(web.page.get_by_role("alert")).to_have_text(FAILED)
    # The only mark that is stored has a fixed value.
    assert read_storage(web.page) == {"servihome-sign-out-pending": "true"}
    new = WebInterface(context.new_page(), web.url)
    new.open("#clientes")
    for tab in (web, other, new):
        expect(tab.heading("Sesión bloqueada")).to_be_visible()
        expect_no_data(tab.page)
        tab.requests.clear()
        tab.page.reload()
        expect(tab.heading("Sesión bloqueada")).to_be_visible()
        expect(tab.heading("Iniciar sesión")).to_have_count(0)
        expect_no_data(tab.page)
        assert requested(tab, "/customers", "/orders", "/auth") == []
    assert count_sessions(server) == 1

    context.unroute("**/auth/logout")
    other.button("Cerrar sesión").click()

    for tab in (web, other, new):
        expect(tab.heading("Iniciar sesión")).to_be_visible()
    assert count_sessions(server) == 0


def test_slow_sign_out(web: WebInterface, customer: None) -> None:
    """TC-E2E-36: the data is removed before the server answers."""
    delayed: list[Route] = []
    web.page.route("**/auth/logout", delayed.append)
    open_customer(web)

    web.button("Cerrar sesión").click()

    expect(web.heading("Cerrando sesión…")).to_be_visible()
    expect_no_data(web.page)
    sign_out = wait_for_request(web.page, delayed)
    # The server has not received the request yet.
    expect_no_data(web.page)
    sign_out.continue_()
    expect(web.page.get_by_role("status")).to_have_text(SIGNED_OUT)


@pytest.mark.parametrize("pending", ["list", "detail", "registration"])
def test_pending_responses_after_signing_out(
    web: WebInterface, customer: None, pending: str
) -> None:
    """TC-E2E-37: a response that arrives after signing out never shows its data.

    Signing out fails, so the same page continues and has to ignore the response.
    """
    web.page.add_init_script(HOLD_RESPONSES)
    web.page.route("**/auth/logout", lambda route: route.abort())
    web.open("#clientes")
    expect(web.row(CUSTOMER)).to_be_visible()
    if pending == "registration":
        web.button("Nuevo cliente").click()
        web.fill_customer(CUSTOMER, PHONE)
    web.page.evaluate("window.holding = true")
    if pending == "list":
        web.page.get_by_role("searchbox").fill("beatriz")
    elif pending == "detail":
        web.button(CUSTOMER).click()
    else:
        web.button("Registrar cliente").click()
    web.page.evaluate("window.arrived")

    web.button("Cerrar sesión").click()
    expect(web.heading("Sesión bloqueada")).to_be_visible()
    web.page.evaluate("window.release()")
    # A complete request gives the page time to process the old response.
    web.page.evaluate("fetch('/health').then((response) => response.json())")

    expect(web.heading("Sesión bloqueada")).to_be_visible()
    expect_no_data(web.page)
    assert web.page.evaluate("window.held") == 1


def test_page_kept_by_the_browser(web: WebInterface, server: LiveServer, customer: None) -> None:
    """TC-E2E-40: a page that the browser keeps has no data, and is loaded again when shown.

    Playwright disables this cache of Chromium, so its two events are simulated. This does not show
    how a real browser keeps and restores the page.
    """
    open_customer(web)

    def notify(event: str) -> None:
        web.page.evaluate(
            "(name) => dispatchEvent(new PageTransitionEvent(name, { persisted: true }))", event
        )

    notify("pagehide")
    expect_no_data(web.page)
    end_sessions(server)
    with web.page.expect_navigation():
        notify("pageshow")

    expect(web.heading("Iniciar sesión")).to_be_visible()
    expect_no_data(web.page)


def test_name_is_shown_as_text(guest: WebInterface) -> None:
    """TC-E2E-43: a name with HTML or a great length is only text."""
    name = "<img src=x onerror=alert(1)> " + "Nombre ficticio muy largo " * 10
    body = {"user": {"username": "ana.ficticia", "name": name}, "expires_in": 1800}
    guest.page.route("**/auth/session", lambda route: route.fulfill(json=body))
    guest.page.route("**/orders", lambda route: route.fulfill(json=[]))
    guest.open()

    expect(guest.page.locator("#user-name")).to_have_text(name.strip())
    expect(guest.page.locator("#user-name img")).to_have_count(0)
    expect(guest.button("Cerrar sesión")).to_be_in_viewport(ratio=1)


@pytest.fixture
def held_sign_in(monkeypatch: pytest.MonkeyPatch) -> Iterator[tuple[Event, Event]]:
    """The real server waits before answering a sign-in. The events are its arrival and its release."""
    arrived, released = Event(), Event()
    verify = auth.verify_password

    def wait_and_verify(*values: str) -> bool:
        arrived.set()
        released.wait(timeout=10)
        return verify(*values)

    monkeypatch.setattr(auth, "verify_password", wait_and_verify)
    yield arrived, released
    released.set()


@pytest.mark.parametrize("fails", [False, True], ids=["confirmed", "failed"])
def test_late_sign_in_after_signing_out(
    guest: WebInterface,
    server: LiveServer,
    administrator: Administrator,
    customer: None,
    session_token: str,
    held_sign_in: tuple[Event, Event],
    fails: bool,
) -> None:
    """TC-E2E-44: a sign-in that is accepted after signing out in another tab does not cancel it.

    The responses are real, and only the one of the sign-in is delayed. When the sign-out can reach the
    server, it also ends the session that the late sign-in started.
    """
    arrived, released = held_sign_in
    context = guest.page.context
    guest.open("#clientes")
    expect(guest.heading("Iniciar sesión")).to_be_visible()
    context.add_cookies([{"name": "servihome_session", "value": session_token, "url": guest.url}])
    other = WebInterface(context.new_page(), guest.url)
    open_customer(other)
    if fails:
        context.route("**/auth/logout", lambda route: route.abort())
    guest.sign_in(administrator.username, administrator.password)
    assert arrived.wait(timeout=10)

    other.button("Cerrar sesión").click()
    expect(guest.heading("Sesión bloqueada")).to_be_visible()
    expect_no_data(other.page)
    with guest.page.expect_response("**/auth/login") as response:
        released.set()
    assert response.value.status == 200

    if fails:
        expect(other.page.get_by_role("alert")).to_have_text(FAILED)
    else:
        expect(other.page.get_by_role("status")).to_have_text(SIGNED_OUT)
    for _ in range(2):
        for tab in (guest, other):
            heading = "Sesión bloqueada" if fails else "Iniciar sesión"
            expect(tab.heading(heading)).to_be_visible()
            expect_no_data(tab.page)
        marks = {"servihome-sign-out-pending": "true"} if fails else {}
        assert read_storage(guest.page) == marks
        for tab in (guest, other):
            tab.page.reload()
    assert count_sessions(server) == (1 if fails else 0)


def test_rejected_origin_is_not_a_permission(guest: WebInterface) -> None:
    """TC-E2E-51: a 403 about the session itself is not explained as a missing permission."""
    message = "Ocurrió un error inesperado en el servidor (código 403)."
    guest.open()
    guest.page.route("**/auth/login", lambda route: route.fulfill(status=403, json={}))
    guest.sign_in("ana.ficticia", "x" * 20)
    expect(guest.page.get_by_role("alert")).to_have_text(message)

    guest.page.route("**/auth/session", lambda route: route.fulfill(status=403, json={}))
    guest.page.reload()
    expect(guest.heading("No se pudo comprobar la sesión")).to_be_visible()
    expect(guest.page.get_by_role("alert")).to_have_text(message)


def test_late_denial_after_signing_out(
    web: WebInterface, customer: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    """TC-E2E-52: a 403 that arrives after signing out does not change the locked page.

    The 403 is real, and only its delay and the failed sign-out are simulated.
    """
    web.page.add_init_script(HOLD_RESPONSES)
    web.page.route("**/auth/logout", lambda route: route.abort())
    web.open("#clientes")
    expect(web.row(CUSTOMER)).to_be_visible()
    monkeypatch.setitem(permissions.PERMISSIONS, "administrator", frozenset())
    web.page.evaluate("window.holding = true")
    with web.page.expect_response("**/customers/1") as response:
        web.button(CUSTOMER).click()
    assert response.value.status == 403
    web.page.evaluate("window.arrived")

    web.button("Cerrar sesión").click()
    expect(web.heading("Sesión bloqueada")).to_be_visible()
    web.page.evaluate("window.release()")
    web.page.evaluate("fetch('/health').then((response) => response.json())")

    expect(web.page.get_by_role("alert")).to_have_text(FAILED)
    expect_no_data(web.page)

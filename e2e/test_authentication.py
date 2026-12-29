"""Sign-in, sign-out and expiry in the browser, with real responses. The simulated ones are in
test_simulated_responses.py."""

import httpx
import pytest
from playwright.sync_api import expect
from support import (
    CUSTOMER,
    ENDED,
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
)


def test_sign_in(guest: WebInterface, administrator: Administrator, customer: None) -> None:
    """TC-E2E-23: the data is only requested and shown after signing in, also after reloading."""
    guest.open("#clientes")
    expect(guest.heading("Iniciar sesión")).to_be_visible()
    expect(guest.page.get_by_label("Usuario", exact=True)).to_be_focused()
    expect(guest.page.get_by_label("Usuario", exact=True)).to_have_attribute(
        "autocomplete", "username"
    )
    password = guest.page.get_by_label("Contraseña")
    expect(password).to_have_attribute("type", "password")
    expect(password).to_have_attribute("autocomplete", "current-password")
    expect(guest.page.get_by_role("navigation")).to_have_count(0)
    assert requested(guest, "/customers", "/orders") == []

    guest.sign_in(administrator.username.upper(), administrator.password)

    for _ in range(2):
        expect(guest.row(CUSTOMER)).to_be_visible()
        expect(guest.page.get_by_text(administrator.name, exact=True)).to_be_visible()
        expect(guest.heading("Iniciar sesión")).to_have_count(0)
        guest.page.reload()
    assert administrator.password not in guest.page.url


def test_nothing_secret_is_stored(
    guest: WebInterface, administrator: Administrator, server: LiveServer, customer: None
) -> None:
    """TC-E2E-24: neither the password, the token nor the data are in the browser storage."""
    guest.open("#clientes")
    assert read_storage(guest.page) == {}
    guest.sign_in(administrator.username, administrator.password)
    expect(guest.row(CUSTOMER)).to_be_visible()

    assert read_storage(guest.page) == {}
    assert guest.page.evaluate("indexedDB.databases()") == []
    assert guest.page.evaluate("caches.keys()") == []
    (cookie,) = guest.page.context.cookies()
    assert (cookie["name"], cookie["httpOnly"], cookie["sameSite"]) == (
        "servihome_session",
        True,
        "Strict",
    )

    guest.button("Cerrar sesión").click()
    expect(guest.heading("Iniciar sesión")).to_be_visible()
    assert read_storage(guest.page) == {}


def test_rejected_sign_in(guest: WebInterface, administrator: Administrator) -> None:
    """TC-E2E-25: the same message is shown for any reason, and the password is removed."""
    guest.open()
    for username, password in (
        (administrator.username, "x" * 20),
        ("unknown.user", administrator.password),
        ("not a username", administrator.password),
    ):
        with guest.page.expect_response("**/auth/login") as response:
            guest.sign_in(username, password)
        assert response.value.status == 401
        expect(guest.page.get_by_role("alert")).to_have_text(
            "El usuario o la contraseña no son correctos."
        )
        expect(guest.page.get_by_label("Usuario", exact=True)).to_have_value(username)
        expect(guest.page.get_by_label("Contraseña")).to_have_value("")
        expect(guest.page.get_by_label("Contraseña")).to_be_focused()

    guest.sign_in(administrator.username, administrator.password)
    expect(guest.heading("Órdenes de servicio")).to_be_visible()


def test_empty_sign_in(guest: WebInterface) -> None:
    """TC-E2E-26: the mandatory fields are identified, and nothing is sent."""
    guest.open()
    guest.button("Iniciar sesión").click()

    expect(guest.page.get_by_label("Usuario", exact=True)).to_be_focused()
    for name in ("Usuario", "Contraseña"):
        control = guest.page.get_by_label(name, exact=True)
        expect(control).to_have_accessible_description("Este campo es obligatorio.")
        expect(control).to_have_attribute("aria-invalid", "true")
    assert guest.registrations() == 0


def test_too_many_attempts(guest: WebInterface, administrator: Administrator) -> None:
    """TC-E2E-27: the wait is explained after five attempts."""
    guest.open()
    for number in range(5):
        with guest.page.expect_response("**/auth/login"):
            guest.sign_in(administrator.username, f"{number}" * 20)
        expect(guest.button("Iniciar sesión")).to_be_enabled()

    guest.sign_in(administrator.username, administrator.password)

    expect(guest.page.get_by_role("alert")).to_have_text(
        "Demasiados intentos. Espere 15 minutos antes de intentarlo de nuevo."
    )


def test_sign_out(web: WebInterface, server: LiveServer, customer: None) -> None:
    """TC-E2E-28: signing out ends the session in the server and removes the data."""
    open_customer(web)
    assert count_sessions(server) == 1

    web.button("Cerrar sesión").click()

    expect(web.heading("Iniciar sesión")).to_be_visible()
    expect(web.page.get_by_role("status")).to_have_text(SIGNED_OUT)
    expect_no_data(web.page)
    assert count_sessions(server) == 0
    web.page.reload()
    expect(web.heading("Iniciar sesión")).to_be_visible()
    expect(web.page.get_by_role("status")).to_have_text("")


def test_session_ends_during_use(web: WebInterface, server: LiveServer, customer: None) -> None:
    """TC-E2E-29: when the server rejects a request, the data is removed."""
    open_customer(web)
    end_sessions(server)

    web.page.get_by_role("searchbox").fill("ana")

    expect(web.heading("Iniciar sesión")).to_be_visible()
    expect(web.page.get_by_role("status")).to_have_text(ENDED)
    expect_no_data(web.page)


def test_registration_without_a_session(
    web: WebInterface, server: LiveServer, administrator: Administrator, api: httpx.Client
) -> None:
    """TC-E2E-30: a registration after the session ended is not saved, sent again or restored."""
    web.open("#ordenes")
    web.button("Nueva orden").click()
    web.field("Descripción").fill("Descripción inventada")
    web.page.goto(f"{web.url}/#clientes")
    web.button("Nuevo cliente").click()
    web.fill_customer(CUSTOMER, PHONE)
    end_sessions(server)
    web.button("Registrar cliente").click()

    expect(web.page.get_by_role("status")).to_have_text(ENDED)
    expect_no_data(web.page)
    assert web.registrations() == 1

    web.sign_in(administrator.username, administrator.password)
    expect(web.page.get_by_text("Todavía no hay clientes registrados.")).to_be_visible()
    web.button("Nuevo cliente").click()
    expect(web.field("Nombre")).to_have_value("")
    web.page.goto(f"{web.url}/#ordenes")
    web.button("Nueva orden").click()
    expect(web.field("Descripción")).to_have_value("")


def test_session_ends_without_use(web: WebInterface, server: LiveServer, customer: None) -> None:
    """TC-E2E-31: the data is removed at the end of the session, without any action.

    The server is asked first, so that activity in another tab is not ignored.
    """
    web.page.clock.install()
    open_customer(web)

    with web.page.expect_response("**/auth/session") as response:
        web.page.clock.fast_forward("30:00")
    assert response.value.status == 200
    expect(web.detail("Teléfono")).to_have_text(PHONE)

    end_sessions(server)
    web.page.clock.fast_forward("30:00")

    expect(web.page.get_by_role("status")).to_have_text(ENDED)
    expect_no_data(web.page)


def test_tabs_are_synchronized(
    web: WebInterface, administrator: Administrator, customer: None
) -> None:
    """TC-E2E-34: signing out or in affects the other tabs immediately."""
    open_customer(web)
    other = WebInterface(web.page.context.new_page(), web.url)
    open_customer(other)

    web.button("Cerrar sesión").click()

    for tab in (other, web):
        expect(tab.heading("Iniciar sesión")).to_be_visible()
        expect_no_data(tab.page)

    other.sign_in(administrator.username, administrator.password)
    for tab in (other, web):
        expect(tab.row(CUSTOMER)).to_be_visible()
        expect(tab.page.get_by_text(administrator.name, exact=True)).to_be_visible()
    assert other.script_errors == []


def test_back_after_signing_out(web: WebInterface, customer: None) -> None:
    """TC-E2E-38: the back and forward buttons do not show the data again."""
    open_customer(web)
    web.page.goto(f"{web.url}/#ordenes")
    expect(web.heading("Órdenes de servicio")).to_be_visible()
    web.page.goto(f"{web.url}/#clientes")
    web.button("Cerrar sesión").click()
    expect(web.page.get_by_role("status")).to_have_text(SIGNED_OUT)
    web.requests.clear()

    for move in (web.page.go_back, web.page.go_back, web.page.go_forward):
        move()
        expect(web.heading("Iniciar sesión")).to_be_visible()
        expect_no_data(web.page)
    assert requested(web, "/customers", "/orders") == []


def test_back_from_another_page(web: WebInterface, server: LiveServer, customer: None) -> None:
    """TC-E2E-39: going back to the application after the session ended does not show the data."""
    open_customer(web)
    web.page.goto(f"{web.url}/health")
    end_sessions(server)

    web.page.go_back()

    expect(web.heading("Iniciar sesión")).to_be_visible()
    expect_no_data(web.page)


def test_keyboard(guest: WebInterface, administrator: Administrator) -> None:
    """TC-E2E-41: signing in and out only needs the keyboard, with a logical order."""
    guest.open()
    keyboard = guest.page.keyboard
    expect(guest.page.get_by_label("Usuario", exact=True)).to_be_focused()
    keyboard.type(administrator.username)
    keyboard.press("Tab")
    expect(guest.page.get_by_label("Contraseña")).to_be_focused()
    keyboard.press("Tab")
    submit = guest.button("Iniciar sesión")
    expect(submit).to_be_focused()
    assert submit.evaluate("(button) => getComputedStyle(button).outlineStyle") == "solid"
    keyboard.press("Shift+Tab")
    keyboard.type(administrator.password)
    keyboard.press("Enter")

    expect(guest.page.get_by_role("navigation")).to_be_visible()
    keyboard.press("Tab")
    expect(guest.button("Cerrar sesión")).to_be_focused()
    keyboard.press("Tab")
    expect(guest.page.get_by_role("link", name="Clientes")).to_be_focused()
    keyboard.press("Shift+Tab")
    keyboard.press("Enter")
    expect(guest.page.get_by_label("Usuario", exact=True)).to_be_focused()


@pytest.mark.parametrize(
    ("width", "height"), [(320, 568), (375, 812), (768, 1024), (1280, 720), (667, 320)]
)
def test_screen_sizes(
    guest: WebInterface, administrator: Administrator, width: int, height: int
) -> None:
    """TC-E2E-42: everything can be reached at each size, without horizontal scrolling."""
    page = guest.page
    page.set_viewport_size({"width": width, "height": height})

    def expect_to_fit() -> None:
        assert page.evaluate("document.documentElement.scrollWidth") <= width

    guest.open()
    guest.sign_in("unknown.user", "x" * 20)
    expect(page.get_by_role("alert")).to_be_visible()
    expect_to_fit()
    for control in (guest.heading("Iniciar sesión"), guest.button("Iniciar sesión")):
        control.scroll_into_view_if_needed()
        expect(control).to_be_in_viewport(ratio=1)

    guest.sign_in(administrator.username, administrator.password)
    expect(guest.button("Cerrar sesión")).to_be_in_viewport(ratio=1)
    expect(page.get_by_role("link", name="Clientes")).to_be_in_viewport(ratio=1)
    expect_to_fit()

    # The header cannot be used while the panel covers it.
    guest.button("Nueva orden").click()
    expect(guest.panel).to_be_visible()
    is_inert = guest.button("Cerrar sesión").evaluate("(button) => !!button.closest('[inert]')")
    assert is_inert == (width <= 1200)
    guest.button("Cerrar panel").click()
    guest.button("Cerrar sesión").click()
    expect(page.get_by_role("status")).to_have_text(SIGNED_OUT)

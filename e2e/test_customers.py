"""End-to-end tests for customers, with the real server and database. All the data is fictional."""

import re
from collections.abc import Callable

import httpx
from playwright.sync_api import expect
from support import LiveServer, WebInterface

REQUIRED = "Este campo es obligatorio."


def test_navigation_and_empty_lists(web: WebInterface) -> None:
    """TC-E2E-01: both views can be reached, and explain that they are empty."""
    page = web.page
    customers = page.get_by_role("link", name="Clientes")
    orders = page.get_by_role("link", name="Órdenes de servicio")

    web.open()
    expect(page.get_by_role("heading", name="Órdenes de servicio")).to_be_visible()
    expect(page.get_by_text("Todavía no hay órdenes de servicio.")).to_be_visible()
    expect(orders).to_have_attribute("aria-current", "page")

    customers.click()
    expect(page).to_have_url(re.compile("#clientes$"))
    expect(page.get_by_role("heading", name="Clientes")).to_be_visible()
    expect(page.get_by_text("Todavía no hay clientes registrados.")).to_be_visible()
    expect(customers).to_have_attribute("aria-current", "page")
    expect(orders).not_to_have_attribute("aria-current", "page")

    page.go_back()
    expect(page.get_by_role("heading", name="Órdenes de servicio")).to_be_visible()


def test_customer_is_registered(web: WebInterface, api: httpx.Client) -> None:
    """TC-E2E-02: a registered customer is shown, saved, and available after reloading."""
    web.open("#clientes")
    web.button("Nuevo cliente").click()
    web.fill_customer("Ana Ficticia", "000-0001", "ana@example.com")
    web.button("Registrar cliente").click()

    expect(web.panel.get_by_role("status")).to_have_text("El cliente se registró correctamente.")
    expect(web.detail("Correo")).to_have_text("ana@example.com")
    expect(web.row("Ana Ficticia")).to_contain_text("000-0001")
    saved = [(c["name"], c["phone"], c["email"]) for c in api.get("/customers").json()]
    assert saved == [("Ana Ficticia", "000-0001", "ana@example.com")]

    web.page.reload()
    web.button("Ana Ficticia").click()
    expect(web.detail("Teléfono")).to_have_text("000-0001")
    expect(web.detail("Número de cliente")).to_have_text("1")


def test_customer_mandatory_fields(web: WebInterface) -> None:
    """TC-E2E-03: mandatory fields are identified, and nothing is sent."""
    web.open("#clientes")
    web.button("Nuevo cliente").click()
    web.field("Teléfono").fill("   ")
    web.button("Registrar cliente").click()

    expect(web.panel.get_by_role("alert")).to_have_text("Revise los campos marcados.")
    expect(web.field("Nombre")).to_have_accessible_description(REQUIRED)
    expect(web.field("Teléfono")).to_have_accessible_description(REQUIRED)
    expect(web.field("Correo (opcional)")).to_have_accessible_description("")
    expect(web.field("Nombre")).to_be_focused()
    assert web.registrations() == 0


def test_customer_search(web: WebInterface, add_customer: Callable[..., str]) -> None:
    """TC-E2E-04: customers are found by name or phone, and an empty result is explained."""
    add_customer("Ana Ficticia", "000-0001")
    add_customer("Luis Inventado", "000-0002")
    web.open("#clientes")
    search = web.page.get_by_role("searchbox", name="Buscar por nombre o teléfono")
    expect(web.row("000-")).to_have_count(2)

    search.fill("inventado")
    expect(web.row("000-")).to_have_count(1)
    expect(web.row("Luis Inventado")).to_be_visible()

    search.fill("0001")
    expect(web.row("Luis Inventado")).to_have_count(0)
    expect(web.row("Ana Ficticia")).to_be_visible()

    search.fill("nadie")
    expect(web.page.get_by_text("No hay clientes que coincidan con «nadie».")).to_be_visible()
    expect(web.page.get_by_role("table")).to_have_count(0)

    search.fill("")
    expect(web.row("000-")).to_have_count(2)


def test_html_is_shown_as_text(web: WebInterface, add_customer: Callable[..., str]) -> None:
    """TC-E2E-06: HTML entered as data is not interpreted."""
    name = "<img src=x> <b>Ana</b>"
    add_customer(name, "000-0001")
    web.open("#clientes")

    web.button(name).click()

    expect(web.panel.get_by_role("heading")).to_have_text(name)
    expect(web.detail("Nombre")).to_have_text(name)
    expect(web.page.get_by_role("main").locator("img, b")).to_have_count(0)


def test_stopped_server(web: WebInterface, server: LiveServer) -> None:
    """TC-E2E-12: without a server, the errors are explained and the values are kept."""
    web.open()
    expect(web.page.get_by_text("Todavía no hay órdenes de servicio.")).to_be_visible()
    server.stop()

    # Windows takes about two seconds to report that a port is closed.
    web.page.get_by_role("link", name="Clientes").click()
    list_error = web.page.get_by_role("alert").filter(has=web.button("Reintentar"))
    expect(list_error).to_contain_text("No se pudo conectar con el servidor.", timeout=20_000)

    web.button("Nuevo cliente").click()
    web.fill_customer("Ana Ficticia", "000-0001")
    web.button("Registrar cliente").click()
    expect(web.panel.get_by_role("alert")).to_contain_text(
        "No se recibió una respuesta válida del servidor.", timeout=20_000
    )
    expect(web.field("Nombre")).to_have_value("Ana Ficticia")
    expect(web.field("Teléfono")).to_have_value("000-0001")
    assert web.registrations() == 1


def test_keyboard(web: WebInterface) -> None:
    """TC-E2E-14: a customer can be registered with the keyboard, and the focus is kept."""
    keyboard = web.page.keyboard
    web.open("#clientes")
    web.button("Nuevo cliente").focus()

    keyboard.press("Enter")
    expect(web.panel.get_by_role("heading", name="Nuevo cliente")).to_be_focused()
    keyboard.press("Tab")
    expect(web.button("Cerrar panel")).to_be_focused()
    for label, text in [
        ("Nombre", "Ana Ficticia"),
        ("Teléfono", "000-0001"),
        ("Correo (opcional)", "ana@example.com"),
    ]:
        keyboard.press("Tab")
        expect(web.field(label)).to_be_focused()
        keyboard.type(text)
    keyboard.press("Enter")

    expect(web.panel.get_by_role("heading", name="Ana Ficticia")).to_be_focused()
    keyboard.press("Escape")
    expect(web.panel).to_have_count(0)
    expect(web.button("Nuevo cliente")).to_be_focused()

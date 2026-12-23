"""Tests with HTTP responses that are simulated or delayed in the browser.

They check how the interface reacts to situations that the real server does not produce on demand.
They do not show that the server responds in that way.
"""

import re
from collections.abc import Callable
from typing import Any

import httpx
import pytest
from playwright.sync_api import Route, expect
from support import WebInterface

pytestmark = pytest.mark.simulated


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

    with web.page.expect_request(old_search):
        search.fill("ana")
    search.fill("luis")
    expect(web.row("Luis Inventado")).to_be_visible()
    expect(web.row("Ana Ficticia")).to_have_count(0)

    delayed[0].fulfill(json=[{"id": 1, "name": "Ana Ficticia", "phone": "000-0001", "email": None}])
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
    form.evaluate("(form) => form.requestSubmit()")
    # The request is only delayed: the real server receives it now.
    delayed[0].continue_()

    expect(web.panel.get_by_role("status")).to_have_text("El cliente se registró correctamente.")
    expect(web.row("Ana Ficticia")).to_have_count(1)
    assert web.registrations() == 1
    assert len(api.get("/customers").json()) == 1

"""End-to-end tests for service orders, with the real server and database. The data is fictional."""

from collections.abc import Callable

import httpx
import pytest
from playwright.sync_api import expect
from sqlalchemy.orm import Session
from support import LiveServer, WebInterface

from app.models import Customer

CATEGORIES = {
    "plumbing": "Plomería",
    "electrical": "Electricidad",
    "appliance_repair": "Reparación de electrodomésticos",
    "general_maintenance": "Mantenimiento general",
    "other": "Otro",
}
PRIORITIES = {"low": "Baja", "normal": "Normal", "high": "Alta", "urgent": "Urgente"}


def test_order_is_created(
    web: WebInterface, api: httpx.Client, add_customer: Callable[..., str]
) -> None:
    """TC-E2E-07: an order is created with its eight fields, and available after reloading."""
    customer = add_customer("Ana Ficticia", "000-0001", "ana@example.com")
    web.open("#ordenes")
    web.button("Nueva orden").click()
    web.fill_order(customer)
    web.button("Crear orden").click()

    expect(web.panel.get_by_role("status")).to_have_text("La orden SRV-00001 se creó correctamente.")
    expect(web.detail("Estado")).to_have_text("Pendiente")
    expect(web.detail("Dirección normalizada")).to_have_text("Cll 0 # 0-00")
    order = api.get("/orders/1").json()
    assert {field: order[field] for field in order if field not in ("created_at", "updated_at")} == {
        "id": 1,
        "order_number": "SRV-00001",
        "customer_id": 1,
        "customer_name": "Ana Ficticia",
        "contact_phone": "000-0001",
        "contact_email": "ana@example.com",
        "municipality": "Municipio Ficticio",
        "original_address": "  Calle  0 # 0-00 ",
        "normalized_address": "Cll 0 # 0-00",
        "address_complement": "Apto 000",
        "service_category": "plumbing",
        "description": "Fuga ficticia",
        "priority": "high",
        "status": "pending",
        "technician_id": None,
        "scheduled_date": None,
        "scheduled_start_time": None,
        "estimated_duration": None,
        "additional_notes": "Nota ficticia",
        "completion_notes": None,
    }

    web.page.reload()
    for text in ("Ana Ficticia", "Plomería", "Alta", "Pendiente"):
        expect(web.row("SRV-00001")).to_contain_text(text)
    web.button("SRV-00001").click()
    expect(web.detail("Notas adicionales")).to_have_text("Nota ficticia")


def test_order_mandatory_fields(web: WebInterface, add_customer: Callable[..., str]) -> None:
    """TC-E2E-08: the six mandatory fields are identified, and nothing is sent."""
    add_customer("Ana Ficticia", "000-0001")
    web.open("#ordenes")
    web.button("Nueva orden").click()
    web.button("Crear orden").click()

    for label in ("Cliente", "Municipio", "Dirección", "Categoría", "Prioridad", "Descripción"):
        expect(web.field(label)).to_have_accessible_description("Este campo es obligatorio.")
    for label in ("Complemento (opcional)", "Notas adicionales (opcional)"):
        expect(web.field(label)).to_have_accessible_description("")
    expect(web.field("Cliente")).to_be_focused()
    assert web.registrations() == 0


def test_labels_are_translated(
    web: WebInterface, api: httpx.Client, add_customer: Callable[..., str]
) -> None:
    """TC-E2E-09: every category and priority is shown in Spanish, in the form and the list."""
    add_customer("Ana Ficticia", "000-0001")
    values = [(category, "normal") for category in CATEGORIES]
    values += [("other", priority) for priority in PRIORITIES]
    for category, priority in values:
        order = {
            "customer_id": 1,
            "municipality": "Municipio Ficticio",
            "original_address": "Calle 0 # 0-00",
            "service_category": category,
            "description": "Problema ficticio",
            "priority": priority,
        }
        api.post("/orders", json=order).raise_for_status()

    web.open("#ordenes")
    for number, (category, priority) in enumerate(values, start=1):
        cells = web.row(f"SRV-{number:05d}").get_by_role("cell")
        expect(cells.nth(2)).to_have_text(CATEGORIES[category])
        expect(cells.nth(3)).to_have_text(PRIORITIES[priority])
        expect(cells.nth(4)).to_have_text("Pendiente")

    web.button("Nueva orden").click()
    expect(web.field("Categoría").get_by_role("option")).to_have_text(
        ["Seleccione una categoría", *CATEGORIES.values()]
    )
    expect(web.field("Prioridad").get_by_role("option")).to_have_text(
        ["Seleccione una prioridad", *PRIORITIES.values()]
    )


def test_customer_no_longer_exists(
    web: WebInterface, server: LiveServer, api: httpx.Client, add_customer: Callable[..., str]
) -> None:
    """TC-E2E-10: a real 404 is explained, and the other values are kept."""
    customer = add_customer("Ana Ficticia", "000-0001")
    other = add_customer("Luis Inventado", "000-0002")
    web.open("#ordenes")
    web.button("Nueva orden").click()
    web.fill_order(customer)
    # The API cannot delete customers, so the test does it in its own database.
    with Session(server.engine) as session, session.begin():
        session.delete(session.get_one(Customer, 1))

    web.button("Crear orden").click()

    expect(web.panel.get_by_role("alert")).to_have_text(
        "El cliente seleccionado ya no existe. Seleccione otro."
    )
    expect(web.field("Cliente").get_by_role("option")).to_have_text(
        ["Seleccione un cliente", other]
    )
    expect(web.field("Dirección")).to_have_value("  Calle  0 # 0-00 ")
    expect(web.field("Descripción")).to_have_value("Fuga ficticia")
    assert web.registrations() == 1
    assert api.get("/orders").json() == []


@pytest.mark.browser_context_args(
    viewport={"width": 375, "height": 812}, is_mobile=True, has_touch=True
)
def test_mobile_size(web: WebInterface, add_customer: Callable[..., str]) -> None:
    """TC-E2E-15: an order can be created at a mobile size, without horizontal scrolling."""

    def expect_no_horizontal_scroll() -> None:
        width = web.page.evaluate("document.documentElement.scrollWidth")
        assert width <= 375

    customer = add_customer("Ana Ficticia", "000-0001")
    web.open("#ordenes")
    web.button("Nueva orden").tap()
    web.fill_order(customer)
    expect_no_horizontal_scroll()
    web.button("Crear orden").tap()

    expect(web.detail("Número de orden")).to_have_text("SRV-00001")
    expect_no_horizontal_scroll()
    web.button("Cerrar panel").tap()
    expect(web.row("SRV-00001")).to_contain_text("Plomería")
    expect_no_horizontal_scroll()

"""Work of an administrative operator, and rejections without permission, in the browser.

- **Available workflow:** the first two tests only use what the application really allows. The operator
  signs in with a password, with the real parameters of the hash.
- **Synthetic rejections:** both administrative roles have every permission today, so nobody can get a
  403 in normal use. The other tests remove a permission from the running server. The rejection is a
  real response of that server, but the situation only exists in the tests.
"""

import secrets
from collections.abc import Callable

import pytest
from playwright.sync_api import Locator, expect
from sqlalchemy import select, update
from sqlalchemy.orm import Session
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
    requested,
)

from app.models import Customer, ServiceOrder, User
from app.services import auth, permissions
from app.services.permissions import Permission

LOAD_DENIED = "No tiene permiso para consultar esta información."
SAVE_DENIED = "No tiene permiso para realizar esta acción. No se guardó ningún registro."
OPTION = f"{CUSTOMER} · {PHONE} · N.º 1"

SetPermissions = Callable[..., None]


@pytest.fixture
def operator(server: LiveServer) -> Administrator:
    """Account of a fictional operator, created like the local command does."""
    account = Administrator("Olga Ficticia", "olga.ficticia", secrets.token_urlsafe(20))
    with Session(server.engine) as session:
        auth.create_operator(
            session, name=account.name, username=account.username, password=account.password
        )
    return account


@pytest.fixture
def records(server: LiveServer) -> None:
    """A fictional customer and an order, saved directly in the database of the test."""
    with Session(server.engine) as session, session.begin():
        session.add(
            ServiceOrder(
                customer=Customer(name=CUSTOMER, phone=PHONE, email=None),
                order_number="SRV-00001",
                customer_name=CUSTOMER,
                contact_phone=PHONE,
                municipality="Municipio Ficticio",
                original_address="Calle 0",
                normalized_address="Cll 0",
                service_category="other",
                description="Descripción inventada",
                priority="low",
                status="pending",
            )
        )


@pytest.fixture
def set_denied(monkeypatch: pytest.MonkeyPatch) -> SetPermissions:
    """Choose which permissions the operator does not have, only in the server of this test."""

    def apply(*denied: Permission) -> None:
        allowed = frozenset(Permission) - set(denied)
        monkeypatch.setitem(permissions.PERMISSIONS, "administrative_operator", allowed)

    return apply


def saved(server: LiveServer) -> tuple[list[str], list[str]]:
    with Session(server.engine) as session:
        customers = session.scalars(select(Customer.name).order_by(Customer.id)).all()
        orders = session.scalars(select(ServiceOrder.order_number).order_by(ServiceOrder.id)).all()
        return list(customers), list(orders)


def list_error(web: WebInterface) -> Locator:
    return web.page.get_by_role("alert").filter(has=web.button("Reintentar"))


def expect_session(web: WebInterface, server: LiveServer, name: str) -> None:
    """The session continues in the page and in the server."""
    expect(web.page.get_by_text(name, exact=True)).to_be_visible()
    expect(web.button("Cerrar sesión")).to_be_visible()
    expect(web.heading("Iniciar sesión")).to_have_count(0)
    assert count_sessions(server) == 1


def test_operator_workflow(
    guest: WebInterface, server: LiveServer, operator: Administrator
) -> None:
    """TC-E2E-45: an operator signs in, works with customers and orders, and signs out."""
    guest.open("#clientes")
    with guest.page.expect_response("**/auth/login") as response:
        guest.sign_in(operator.username, operator.password)
    assert response.value.status == 200
    expect(guest.page.get_by_text(operator.name, exact=True)).to_be_visible()
    expect(guest.page.get_by_text("Todavía no hay clientes registrados.")).to_be_visible()

    for name, phone in ((CUSTOMER, PHONE), ("Luis Inventado", "000-0002")):
        guest.button("Nuevo cliente").click()
        guest.fill_customer(name, phone)
        guest.button("Registrar cliente").click()
        expect(guest.panel.get_by_role("status")).to_have_text(
            "El cliente se registró correctamente."
        )
        guest.button("Cerrar panel").click()
    expect(guest.row("000-")).to_have_count(2)

    guest.page.get_by_role("searchbox").fill("beatriz")
    expect(guest.row("000-")).to_have_count(1)
    guest.button(CUSTOMER).click()
    expect(guest.detail("Teléfono")).to_have_text(PHONE)
    guest.button("Cerrar panel").click()

    guest.page.get_by_role("link", name="Órdenes de servicio").click()
    expect(guest.page.get_by_text("Todavía no hay órdenes de servicio.")).to_be_visible()
    guest.button("Nueva orden").click()
    guest.fill_order(OPTION)
    guest.button("Crear orden").click()
    expect(guest.panel.get_by_role("status")).to_have_text(
        "La orden SRV-00001 se creó correctamente."
    )

    guest.page.reload()
    guest.button("SRV-00001").click()
    expect(guest.detail("Cliente")).to_have_text(CUSTOMER)
    expect(guest.detail("Descripción")).to_have_text("Fuga ficticia")
    guest.button("Cerrar panel").click()
    assert saved(server) == ([CUSTOMER, "Luis Inventado"], ["SRV-00001"])

    guest.button("Cerrar sesión").click()
    expect(guest.page.get_by_role("status")).to_have_text(SIGNED_OUT)
    expect_no_data(guest.page)
    assert count_sessions(server) == 0


def test_operator_becomes_a_technician(
    guest: WebInterface, server: LiveServer, operator: Administrator, records: None
) -> None:
    """TC-E2E-46: a technician has no access. The open session ends, and signing in is rejected."""
    guest.open("#clientes")
    guest.sign_in(operator.username, operator.password)
    expect(guest.row(CUSTOMER)).to_be_visible()

    with Session(server.engine) as session, session.begin():
        session.execute(update(User).values(role="field_technician"))
    guest.button(CUSTOMER).click()

    expect(guest.heading("Iniciar sesión")).to_be_visible()
    expect(guest.page.get_by_role("status")).to_have_text(ENDED)
    expect_no_data(guest.page)
    guest.sign_in(operator.username, operator.password)
    expect(guest.page.get_by_role("alert")).to_have_text(
        "El usuario o la contraseña no son correctos."
    )
    expect_no_data(guest.page)


@pytest.mark.parametrize(
    ("view", "permission", "text"),
    [
        ("#clientes", Permission.CONSULT_CUSTOMERS, CUSTOMER),
        ("#ordenes", Permission.CONSULT_ALL_ORDERS, "SRV-00001"),
    ],
    ids=["customers", "orders"],
)
def test_consulting_is_denied(
    guest: WebInterface,
    server: LiveServer,
    operator: Administrator,
    records: None,
    set_denied: SetPermissions,
    view: str,
    permission: Permission,
    text: str,
) -> None:
    """TC-E2E-47: a denied detail or list is explained, and the session continues."""
    guest.open(view)
    guest.sign_in(operator.username, operator.password)
    expect(guest.row(text)).to_be_visible()

    set_denied(permission)
    guest.button(text).click()
    expect(guest.panel.get_by_role("alert")).to_have_text(LOAD_DENIED)
    expect(guest.panel.get_by_role("term")).to_have_count(0)
    guest.button("Cerrar panel").click()
    expect_session(guest, server, operator.name)

    guest.page.reload()
    expect(list_error(guest)).to_contain_text(LOAD_DENIED)
    expect(guest.page.get_by_role("table")).to_have_count(0)
    assert PHONE not in guest.page.content()
    expect_session(guest, server, operator.name)

    set_denied()
    guest.button("Reintentar").click()
    expect(guest.row(text)).to_be_visible()
    expect(list_error(guest)).to_have_count(0)


def test_customer_registration_is_denied(
    guest: WebInterface, server: LiveServer, operator: Administrator, set_denied: SetPermissions
) -> None:
    """TC-E2E-48: a denied registration saves nothing, keeps the values and can be sent again."""
    guest.open("#clientes")
    guest.sign_in(operator.username, operator.password)
    guest.button("Nuevo cliente").click()
    guest.fill_customer(CUSTOMER, PHONE, "beatriz@example.com")
    set_denied(Permission.REGISTER_CUSTOMERS)
    guest.requests.clear()

    guest.button("Registrar cliente").click()

    expect(guest.panel.get_by_role("alert")).to_have_text(SAVE_DENIED)
    for label, value in (
        ("Nombre", CUSTOMER),
        ("Teléfono", PHONE),
        ("Correo (opcional)", "beatriz@example.com"),
    ):
        expect(guest.field(label)).to_have_value(value)
        expect(guest.field(label)).to_be_editable()
    expect(guest.button("Registrar cliente")).to_be_enabled()
    expect_session(guest, server, operator.name)
    assert guest.registrations() == 1
    assert saved(server) == ([], [])

    set_denied()
    guest.button("Registrar cliente").click()
    expect(guest.panel.get_by_role("status")).to_have_text("El cliente se registró correctamente.")
    assert saved(server) == ([CUSTOMER], [])


def test_order_creation_is_denied(
    guest: WebInterface,
    server: LiveServer,
    operator: Administrator,
    records: None,
    set_denied: SetPermissions,
) -> None:
    """TC-E2E-49: the same for an order, with its eight fields."""
    guest.open("#ordenes")
    guest.sign_in(operator.username, operator.password)
    guest.button("Nueva orden").click()
    guest.fill_order(OPTION)
    controls = guest.panel.locator("input, select, textarea")
    values = "(items) => items.map((item) => item.value)"
    before = controls.evaluate_all(values)
    set_denied(Permission.CREATE_ORDERS)
    guest.requests.clear()

    guest.button("Crear orden").click()

    expect(guest.panel.get_by_role("alert")).to_have_text(SAVE_DENIED)
    assert len(before) == 8 and all(before)
    assert controls.evaluate_all(values) == before
    expect(guest.field("Descripción")).to_be_editable()
    expect(guest.button("Crear orden")).to_be_enabled()
    expect_session(guest, server, operator.name)
    assert guest.registrations() == 1
    assert saved(server) == ([CUSTOMER], ["SRV-00001"])

    set_denied()
    guest.button("Crear orden").click()
    expect(guest.panel.get_by_role("status")).to_have_text(
        "La orden SRV-00002 se creó correctamente."
    )


@pytest.mark.parametrize("ending", ["expired", "signed-out"])
def test_session_still_ends_after_a_denial(
    guest: WebInterface,
    server: LiveServer,
    operator: Administrator,
    records: None,
    set_denied: SetPermissions,
    ending: str,
) -> None:
    """TC-E2E-50: a 403 does not affect other tabs. A later 401 or sign-out ends every tab."""
    guest.open("#clientes")
    guest.sign_in(operator.username, operator.password)
    expect(guest.row(CUSTOMER)).to_be_visible()
    other = WebInterface(guest.page.context.new_page(), guest.url)
    other.open("#clientes")
    expect(other.row(CUSTOMER)).to_be_visible()
    other.requests.clear()

    set_denied(Permission.CONSULT_CUSTOMERS)
    guest.button(CUSTOMER).click()
    expect(guest.panel.get_by_role("alert")).to_have_text(LOAD_DENIED)
    guest.button("Cerrar panel").click()
    expect(other.row(CUSTOMER)).to_be_visible()
    assert requested(other, "/") == []

    if ending == "expired":
        end_sessions(server)
        guest.button(CUSTOMER).click()
        expect(guest.heading("Iniciar sesión")).to_be_visible()
        expect(guest.page.get_by_role("status")).to_have_text(ENDED)
    else:
        guest.button("Cerrar sesión").click()
        expect(guest.page.get_by_role("status")).to_have_text(SIGNED_OUT)
    for tab in (guest, other):
        expect(tab.heading("Iniciar sesión")).to_be_visible()
        expect_no_data(tab.page)
    assert other.script_errors == []

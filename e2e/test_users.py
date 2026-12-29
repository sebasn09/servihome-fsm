"""Accounts in the browser, with the real server and database. All the data is fictional.

The situations that need simulated or delayed responses are in test_simulated_responses.py.
"""

import re
import secrets
from collections.abc import Callable

import httpx
import pytest
from playwright.sync_api import Browser, expect
from sqlalchemy import text
from sqlalchemy.orm import Session
from support import (
    ENDED,
    Administrator,
    LiveServer,
    WebInterface,
    account_events,
    count_sessions,
    end_sessions,
    expect_no_data,
    find_account,
)

from app.models import User
from app.services import auth

ACTOR = "Administración Ficticia"
TECHNICIAN = "Luis Inventado"
DEACTIVATED = "La cuenta se desactivó correctamente."
REACTIVATED = "La cuenta se reactivó correctamente."
BUSY = "El sistema está ocupado en este momento. No se guardó ningún cambio. Inténtelo de nuevo."
PASSWORD_AFTER_REACTIVATING = (
    "Después de reactivar la cuenta, solicite al responsable técnico del sistema que establezca una "
    "nueva contraseña. La contraseña anterior ya no funcionará."
)
PASSWORD_NEEDED = (
    "Solicite ahora al responsable técnico del sistema que establezca una nueva contraseña. "
    "La contraseña anterior ya no funciona."
)
CHANGE = re.compile("Desactivar|Reactivar|Cambiar")

AddTechnician = Callable[[str], int]


def open_account(web: WebInterface, name: str) -> None:
    web.open("#usuarios")
    web.button(name).click()
    expect(web.detail("Nombre")).to_have_text(name)


def expect_state(web: WebInterface, name: str, state: str) -> None:
    """The panel and the list show the same state."""
    expect(web.detail("Estado")).to_have_text(state)
    expect(web.row(name).get_by_text(state, exact=True)).to_be_visible()


def find_registered(web: WebInterface, server: LiveServer) -> User:
    """The new technician, whose number is in the message."""
    status = web.panel.get_by_role("status")
    expect(status).to_contain_text("El técnico se registró con el número de usuario")
    account = find_account(server, TECHNICIAN)
    expect(status).to_have_text(f"El técnico se registró con el número de usuario {account.id}.")
    return account


def test_empty_list_of_an_operator(guest: WebInterface, operator: Administrator) -> None:
    """TC-E2E-53: orders are still the initial view, and the empty list is explained."""
    guest.open()
    guest.sign_in(operator.username, operator.password)
    expect(guest.heading("Órdenes de servicio")).to_be_visible()

    guest.page.get_by_role("link", name="Usuarios").click()
    expect(guest.page).to_have_url(re.compile("#usuarios$"))
    expect(guest.heading("Usuarios")).to_be_visible()
    expect(guest.page.get_by_text("Todavía no hay técnicos registrados.")).to_be_visible()


def test_technician_is_registered(web: WebInterface, server: LiveServer) -> None:
    """TC-E2E-54: a technician is registered, saved, and available after reloading."""
    web.open("#usuarios")
    web.button("Nuevo técnico").click()
    web.button("Registrar técnico").click()
    expect(web.field("Nombre")).to_be_focused()
    expect(web.field("Nombre")).to_have_accessible_description(
        re.compile("Este campo es obligatorio.*todavía no pueden iniciar sesión")
    )
    assert web.registrations() == 0

    web.field("Nombre").fill(TECHNICIAN)
    web.button("Registrar técnico").click()
    account = find_registered(web, server)
    assert (account.role, account.is_active) == ("field_technician", True)
    assert account_events(server, TECHNICIAN) == [("test-admin", "created")]

    web.page.reload()
    web.button(TECHNICIAN).click()
    expect(web.detail("Número de usuario")).to_have_text(str(account.id))
    expect(web.detail("Usuario")).to_have_text("No tiene")
    expect(web.detail("Rol")).to_have_text("Técnico de campo")
    expect_state(web, TECHNICIAN, "Activo")


def test_canceled_change(
    web: WebInterface, server: LiveServer, add_technician: AddTechnician
) -> None:
    """TC-E2E-55: the confirmation explains the change. Without confirming it, nothing is sent."""
    number = add_technician(TECHNICIAN)
    open_account(web, TECHNICIAN)
    web.button("Desactivar cuenta").click()

    expect(web.heading("¿Desactivar esta cuenta?")).to_be_focused()
    expect(web.detail("Número de usuario")).to_have_text(str(number))
    expect(web.detail("Nombre")).to_have_text(TECHNICIAN)
    expect(web.panel).to_contain_text("Sus órdenes de servicio y su historial no cambiarán.")

    web.button("Cancelar").click()
    expect(web.heading(TECHNICIAN)).to_be_focused()
    expect_state(web, TECHNICIAN, "Activo")
    web.button("Desactivar cuenta").click()
    web.page.keyboard.press("Escape")
    expect(web.panel).to_have_count(0)
    expect(web.button(TECHNICIAN)).to_be_focused()
    web.button(TECHNICIAN).click()
    web.button("Desactivar cuenta").click()
    web.button("Cerrar panel").click()

    web.page.reload()
    expect(web.row(TECHNICIAN)).to_contain_text("Activo")
    assert web.changes() == []
    assert find_account(server, TECHNICIAN).is_active
    assert account_events(server, TECHNICIAN) == [("test-admin", "created")]


def test_technician_state(
    web: WebInterface, server: LiveServer, add_technician: AddTechnician
) -> None:
    """TC-E2E-56: a technician is deactivated and reactivated, and it persists after reloading."""
    add_technician(TECHNICIAN)
    open_account(web, TECHNICIAN)
    expect(web.panel.get_by_role("button", name="Cambiar")).to_have_count(0)

    for action, result, state in (
        ("Desactivar cuenta", DEACTIVATED, "Inactivo"),
        ("Reactivar cuenta", REACTIVATED, "Activo"),
    ):
        web.button(action).click()
        web.button(action).click()
        # A technician has no password, so nothing else is explained.
        expect(web.panel.get_by_role("status")).to_have_text(result)
        expect_state(web, TECHNICIAN, state)
        web.page.reload()
        web.button(TECHNICIAN).click()
        expect_state(web, TECHNICIAN, state)

    assert find_account(server, TECHNICIAN).is_active
    assert account_events(server, TECHNICIAN) == [
        ("test-admin", "created"),
        ("test-admin", "deactivated"),
        ("test-admin", "reactivated"),
    ]


def test_identical_names(
    web: WebInterface, api: httpx.Client, add_technician: AddTechnician
) -> None:
    """TC-E2E-57: the number identifies each technician in the list, the detail and the change."""
    first, second = add_technician(TECHNICIAN), add_technician(TECHNICIAN)
    web.open("#usuarios")
    expect(web.row(TECHNICIAN)).to_have_count(2)

    web.page.get_by_role("button", name=f"{TECHNICIAN}, N.º {second}", exact=True).click()
    expect(web.detail("Número de usuario")).to_have_text(str(second))
    web.button("Desactivar cuenta").click()
    expect(web.detail("Número de usuario")).to_have_text(str(second))
    web.button("Desactivar cuenta").click()

    expect(web.panel.get_by_role("status")).to_have_text(DEACTIVATED)
    expect(web.detail("Número de usuario")).to_have_text(str(second))
    assert web.changes() == [f"/users/{second}/state"]
    states = {account["id"]: account["is_active"] for account in api.get("/users").json()}
    assert (states[first], states[second]) == (True, False)


@pytest.mark.parametrize("width", [320, 1280])
@pytest.mark.parametrize(
    "name",
    [
        "María-José Ñandú " * 12 + "Fin",
        "W" * 200,
        "李小龍 Ωmega 👩🏽‍🔧 e\u0301",
        "<b>Ana</b> & <img src=x>",
    ],
    ids=["long", "one-word", "unicode", "html"],
)
def test_unusual_names(
    web: WebInterface, server: LiveServer, add_technician: AddTechnician, name: str, width: int
) -> None:
    """TC-E2E-58: long names, Unicode and HTML are shown complete, as text, and fit in the page."""
    web.page.set_viewport_size({"width": width, "height": 720})
    add_technician(name)
    web.open("#usuarios")
    opener = web.page.get_by_role("row").filter(has_text="Técnico de campo").get_by_role("button")
    assert opener.text_content() == name

    def expect_to_fit() -> None:
        assert web.page.evaluate("""() => {
            const areas = document.querySelectorAll("html, .list-area, .panel-body");
            return [...areas].every((area) => area.scrollWidth <= area.clientWidth);
        }""")

    expect_to_fit()
    opener.click()
    expect(web.detail("Rol")).to_have_text("Técnico de campo")
    assert web.detail("Nombre").text_content() == name
    expect_to_fit()
    web.button("Desactivar cuenta").click()
    assert web.detail("Nombre").text_content() == name
    expect_to_fit()
    # However long the name is, the consequences, the number and the buttons do not need scrolling.
    for control in (
        web.panel.get_by_text("Sus órdenes de servicio y su historial no cambiarán."),
        web.detail("Número de usuario"),
        web.button("Cancelar"),
        web.button("Desactivar cuenta"),
    ):
        expect(control).to_be_in_viewport(ratio=1)
    # The rest of the account can still be reached.
    web.detail("Estado").scroll_into_view_if_needed()
    expect(web.detail("Estado")).to_be_in_viewport(ratio=1)
    web.button("Desactivar cuenta").click()
    expect(web.panel.get_by_role("status")).to_have_text(DEACTIVATED)
    expect(web.page.get_by_role("main").locator("img, b")).to_have_count(0)
    assert not find_account(server, name).is_active


def test_own_account(web: WebInterface, server: LiveServer, api: httpx.Client) -> None:
    """TC-E2E-59: the own account is the one that the API protects, and has no actions."""
    web.open("#usuarios")
    expect(web.row(ACTOR)).to_contain_text("(su cuenta)")
    web.button(ACTOR).click()

    expect(web.panel).to_contain_text("Solo otro administrador puede cambiar su estado o su rol.")
    expect(web.panel.get_by_role("button", name=CHANGE)).to_have_count(0)
    # The interface compares the username, and the API compares the ID. Both find the same account.
    number = web.detail("Número de usuario").text_content()
    response = api.put(f"/users/{number}/state", json={"is_active": False})
    assert response.status_code == 409
    assert response.json() == {"detail": "Your own account cannot be changed"}


def test_same_name_as_the_own_account(
    guest: WebInterface, server: LiveServer, administrator: Administrator
) -> None:
    """TC-E2E-59: the username decides, even if it was typed differently or the name is repeated."""
    with Session(server.engine) as session:
        auth.create_administrator(
            session,
            name=administrator.name,
            username="otra.ficticia",
            password=secrets.token_urlsafe(20),
        )
    guest.open("#usuarios")
    guest.sign_in(f" {administrator.username.upper()} ", administrator.password)

    expect(guest.row(administrator.name)).to_have_count(2)
    own = guest.row("(su cuenta)")
    expect(own).to_have_count(1)
    expect(own).to_contain_text(administrator.username)
    guest.row("otra.ficticia").get_by_role("button").click()
    expect(guest.button("Desactivar cuenta")).to_be_visible()


def test_operator_only_manages_technicians(
    guest: WebInterface,
    server: LiveServer,
    administrator: Administrator,
    operator: Administrator,
) -> None:
    """TC-E2E-60: an operator manages technicians, and never sees other accounts or role controls."""
    guest.open("#usuarios")
    guest.sign_in(operator.username, operator.password)
    guest.button("Nuevo técnico").click()
    guest.field("Nombre").fill(TECHNICIAN)
    guest.button("Registrar técnico").click()
    find_registered(guest, server)

    # The header and the technician.
    expect(guest.page.get_by_role("row")).to_have_count(2)
    main = guest.page.get_by_role("main")
    for hidden in (administrator.name, administrator.username, operator.name, operator.username):
        expect(main).not_to_contain_text(hidden)
    expect(guest.panel.get_by_role("button", name=CHANGE)).to_have_count(1)
    guest.button("Desactivar cuenta").click()
    guest.button("Desactivar cuenta").click()

    expect(guest.panel.get_by_role("status")).to_have_text(DEACTIVATED)
    expect(guest.panel.get_by_role("button", name=CHANGE)).to_have_count(1)
    expect(guest.button("Reactivar cuenta")).to_be_visible()
    assert account_events(server, TECHNICIAN) == [
        (operator.username, "created"),
        (operator.username, "deactivated"),
    ]


def test_operator_state(
    web: WebInterface, server: LiveServer, operator: Administrator, browser: Browser
) -> None:
    """TC-E2E-61: deactivating ends the open page. A new password is needed after reactivating."""
    context = browser.new_context()
    try:
        other = WebInterface(context.new_page(), web.url)
        other.open("#usuarios")
        other.sign_in(operator.username, operator.password)
        expect(other.button("Cerrar sesión")).to_be_visible()

        open_account(web, operator.name)
        web.button("Desactivar cuenta").click()
        expect(web.panel).to_contain_text("Se cerrarán las sesiones abiertas de esta persona")
        web.button("Desactivar cuenta").click()
        expect(web.panel.get_by_role("status")).to_have_text(DEACTIVATED)
        assert count_sessions(server) == 1

        other.button("Nuevo técnico").click()
        other.field("Nombre").fill(TECHNICIAN)
        other.button("Registrar técnico").click()
        expect(other.page.get_by_role("status")).to_have_text(ENDED)
        expect_no_data(other.page)

        web.button("Reactivar cuenta").click()
        expect(web.panel).to_contain_text(PASSWORD_AFTER_REACTIVATING)
        web.button("Reactivar cuenta").click()
        status = web.panel.get_by_role("status")
        expect(status).to_have_text(f"{REACTIVATED}{PASSWORD_NEEDED}")

        other.sign_in(operator.username, operator.password)
        expect(other.page.get_by_role("alert")).to_have_text(
            "El usuario o la contraseña no son correctos."
        )
        password = secrets.token_urlsafe(20)
        with Session(server.engine) as session:
            auth.reset_password(session, username=operator.username, password=password)
        other.sign_in(operator.username, password)
        expect(other.button("Cerrar sesión")).to_be_visible()
        assert other.script_errors == []
    finally:
        context.close()


def test_role_change(web: WebInterface, server: LiveServer, operator: Administrator) -> None:
    """TC-E2E-62: the role changes in both directions, and each confirmation explains its effects."""
    open_account(web, operator.name)
    for action, role, effect in (
        ("Cambiar a administrador", "Administrador", "podrá administrar todas las cuentas"),
        ("Cambiar a operador administrativo", "Operador administrativo", "ya no podrá administrar"),
    ):
        web.button(action).click()
        expect(web.detail("Usuario")).to_have_text(operator.username)
        expect(web.panel).to_contain_text(effect)
        expect(web.panel).to_contain_text("Se cerrarán sus sesiones abiertas.")
        web.button(action).click()
        expect(web.panel.get_by_role("status")).to_have_text("El rol se cambió correctamente.")
        expect(web.detail("Rol")).to_have_text(role)
        expect(web.row(operator.name)).to_contain_text(role)

    web.page.reload()
    expect(web.row(operator.name)).to_contain_text("Operador administrativo")
    assert find_account(server, operator.name).role == "administrative_operator"
    assert account_events(server, operator.name)[-2:] == [
        ("test-admin", "changed_to_administrator"),
        ("test-admin", "changed_to_administrative_operator"),
    ]


@pytest.mark.parametrize("content", ["detail", "confirmation"])
def test_session_ends_with_an_open_panel(
    web: WebInterface, server: LiveServer, add_technician: AddTechnician, content: str
) -> None:
    """TC-E2E-63: a change after the session ended is not saved, and the data is removed."""
    add_technician(TECHNICIAN)
    open_account(web, TECHNICIAN)
    if content == "confirmation":
        web.button("Desactivar cuenta").click()
    end_sessions(server)

    if content == "confirmation":
        web.button("Desactivar cuenta").click()
    else:
        web.button("Nuevo técnico").click()
        web.field("Nombre").fill("Otro Inventado")
        web.button("Registrar técnico").click()

    expect(web.page.get_by_role("status")).to_have_text(ENDED)
    expect_no_data(web.page)
    assert TECHNICIAN not in web.page.content()
    assert find_account(server, TECHNICIAN).is_active


def test_stale_account(
    web: WebInterface, server: LiveServer, api: httpx.Client, operator: Administrator
) -> None:
    """TC-E2E-64: a change by someone else is shown again, and never undone by accident."""
    open_account(web, operator.name)
    web.button("Desactivar cuenta").click()
    number = find_account(server, operator.name).id
    api.put(f"/users/{number}/role", json={"role": "administrator"}).raise_for_status()
    api.put(f"/users/{number}/state", json={"is_active": False}).raise_for_status()

    web.button("Cancelar").click()
    expect(web.detail("Rol")).to_have_text("Administrador")
    expect(web.detail("Estado")).to_have_text("Inactivo")
    expect(web.button("Reactivar cuenta")).to_be_visible()

    # The same change again is accepted, and shows the current account.
    web.button("Cambiar a operador administrativo").click()
    expect(web.panel).to_contain_text("La cuenta seguirá inactiva.")
    api.put(f"/users/{number}/role", json={"role": "administrative_operator"}).raise_for_status()
    web.button("Cambiar a operador administrativo").click()
    expect(web.panel.get_by_role("status")).to_have_text("El rol se cambió correctamente.")
    expect(web.detail("Estado")).to_have_text("Inactivo")
    actions = [action for _, action in account_events(server, operator.name)]
    assert actions.count("changed_to_administrative_operator") == 1


def test_busy_database(
    web: WebInterface, server: LiveServer, add_technician: AddTechnician
) -> None:
    """TC-E2E-65: while another connection has the real lock, nothing is saved. Later it works."""
    add_technician(TECHNICIAN)
    open_account(web, TECHNICIAN)
    web.button("Desactivar cuenta").click()

    with server.engine.connect() as connection:
        connection.execute(text("BEGIN IMMEDIATE"))
        with web.page.expect_response("**/state", timeout=20_000) as response:
            web.button("Desactivar cuenta").click()
        assert response.value.status == 503
        expect(web.panel.get_by_role("alert")).to_have_text(BUSY)
        connection.rollback()
    assert find_account(server, TECHNICIAN).is_active
    assert len(web.changes()) == 1

    web.button("Desactivar cuenta").click()
    expect(web.panel.get_by_role("status")).to_have_text(DEACTIVATED)
    assert not find_account(server, TECHNICIAN).is_active


def test_account_change_with_the_keyboard(
    web: WebInterface, server: LiveServer, add_technician: AddTechnician
) -> None:
    """TC-E2E-66: the complete change only needs the keyboard, and the focus is always visible."""
    add_technician(TECHNICIAN)
    web.open("#usuarios")
    keyboard = web.page.keyboard
    web.button(TECHNICIAN).focus()
    keyboard.press("Enter")
    expect(web.button("Desactivar cuenta")).to_be_visible()
    expect(web.heading(TECHNICIAN)).to_be_focused()
    keyboard.press("Tab")
    expect(web.button("Cerrar panel")).to_be_focused()
    keyboard.press("Tab")
    expect(web.button("Desactivar cuenta")).to_be_focused()
    keyboard.press("Enter")

    # The confirming button is never focused by itself, so a repeated key does not confirm it.
    expect(web.heading("¿Desactivar esta cuenta?")).to_be_focused()
    keyboard.press("Enter")
    keyboard.press("Tab")
    keyboard.press("Tab")
    expect(web.button("Cancelar")).to_be_focused()
    assert web.changes() == []
    keyboard.press("Tab")
    confirm = web.button("Desactivar cuenta")
    expect(confirm).to_be_focused()
    assert confirm.evaluate("(button) => getComputedStyle(button).outlineStyle") == "solid"
    keyboard.press("Enter")

    expect(web.panel.get_by_role("status")).to_have_text(DEACTIVATED)
    expect(web.heading(TECHNICIAN)).to_be_focused()
    keyboard.press("Escape")
    expect(web.heading("Usuarios")).to_be_focused()
    assert not find_account(server, TECHNICIAN).is_active


@pytest.mark.parametrize(
    ("width", "height"), [(320, 568), (375, 812), (768, 1024), (1024, 768), (1280, 720)]
)
def test_users_screen_sizes(
    web: WebInterface, operator: Administrator, width: int, height: int
) -> None:
    """TC-E2E-67: every step can be reached at each size, without horizontal scrolling."""
    page = web.page
    page.set_viewport_size({"width": width, "height": height})

    def expect_to_fit() -> None:
        assert page.evaluate("document.documentElement.scrollWidth") <= width

    web.open("#usuarios")
    for name in ("Clientes", "Órdenes de servicio", "Usuarios"):
        expect(page.get_by_role("link", name=name)).to_be_in_viewport(ratio=1)
    expect(web.row(operator.username)).to_be_visible()
    expect_to_fit()

    web.button("Nuevo técnico").click()
    expect(web.button("Registrar técnico")).to_be_in_viewport(ratio=1)
    expect_to_fit()
    web.button("Cancelar").click()

    web.button(operator.name).click()
    change = web.button("Cambiar a administrador")
    change.scroll_into_view_if_needed()
    expect(change).to_be_in_viewport(ratio=1)
    expect_to_fit()
    change.click()
    # The account, the first consequence and the buttons are visible without scrolling.
    for control in (
        web.detail("Número de usuario"),
        web.detail("Nombre"),
        web.panel.get_by_text("Esta persona podrá administrar todas las cuentas"),
        web.button("Cancelar"),
        web.button("Cambiar a administrador"),
    ):
        expect(control).to_be_in_viewport(ratio=1)
    expect_to_fit()


def contrast(web: WebInterface, button: str) -> tuple[str, float]:
    """Background of a button, and its contrast with the text (WCAG)."""
    colors = web.button(button).evaluate(
        "(item) => [getComputedStyle(item).backgroundColor, getComputedStyle(item).color]"
    )

    def luminance(color: str) -> float:
        channels = [int(value) / 255 for value in re.findall(r"\d+", color)[:3]]
        linear = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in channels]
        return 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2]

    dark, light = sorted(map(luminance, colors))
    return colors[0], (light + 0.05) / (dark + 0.05)


def test_danger_style(web: WebInterface, operator: Administrator) -> None:
    """TC-E2E-74: only the confirmation of a deactivation is red, and its text can be read."""
    web.open("#usuarios")
    primary, _ = contrast(web, "Nuevo técnico")
    web.button(operator.name).click()

    for action, dangerous in (
        ("Desactivar cuenta", True),
        ("Cambiar a administrador", False),
        ("Desactivar cuenta", True),
    ):
        web.button(action).click()
        # Without and with the pointer over the button.
        web.page.mouse.move(0, 0)
        background, ratio = contrast(web, action)
        assert background == ("rgb(185, 28, 28)" if dangerous else primary)
        assert ratio >= 4.5
        web.button(action).hover()
        hovered, ratio = contrast(web, action)
        assert hovered != background
        assert ratio >= 4.5
        web.button("Cancelar").click()


@pytest.mark.parametrize("width", [1201, 1280, 1366])
def test_usernames_next_to_the_panel(web: WebInterface, server: LiveServer, width: int) -> None:
    """TC-E2E-75: ordinary usernames stay in one line. A long one is divided after a separator."""
    web.page.set_viewport_size({"width": width, "height": 768})
    long_name = "maria-fernanda.inventada_segunda"
    for username in ("olga.ficticia", long_name):
        password = secrets.token_urlsafe(20)
        with Session(server.engine) as session:
            auth.create_operator(session, name="Ana", username=username, password=password)
    web.open("#usuarios")
    web.button(ACTOR).click()
    expect(web.panel).to_be_visible()

    def lines(text: str) -> list[str]:
        """Text of each line that the browser shows in a cell."""
        return web.page.get_by_role("cell", name=text, exact=True).evaluate("""(cell) => {
            const walker = document.createTreeWalker(cell, NodeFilter.SHOW_TEXT);
            const lines = new Map();
            while (walker.nextNode()) {
                for (let i = 0; i < walker.currentNode.length; i += 1) {
                    const range = document.createRange();
                    range.setStart(walker.currentNode, i);
                    range.setEnd(walker.currentNode, i + 1);
                    const top = Math.round(range.getBoundingClientRect().top);
                    lines.set(top, (lines.get(top) ?? "") + range.toString());
                }
            }
            return [...lines.values()];
        }""")

    assert lines("test-admin") == ["test-admin"]
    assert lines("olga.ficticia") == ["olga.ficticia"]
    divided = lines(long_name)
    assert "".join(divided) == long_name
    assert all(line[-1] in "._-" for line in divided[:-1])
    script = "(area) => area.scrollWidth <= area.clientWidth"
    assert web.page.locator("#users-view .list-area").evaluate(script)


@pytest.mark.parametrize(("width", "height"), [(640, 360), (683, 384), (512, 384)])
def test_zoom(
    web: WebInterface, server: LiveServer, operator: Administrator, width: int, height: int
) -> None:
    """TC-E2E-76: screens of 1280, 1366 and 1024 pixels with a zoom of 200%, using the keyboard.

    The browser gives the page half of the pixels in each direction, which is the size used here.
    """
    page = web.page
    page.set_viewport_size({"width": width, "height": height})
    web.open("#usuarios")
    web.button("Nuevo técnico").click()
    for control in (web.field("Nombre"), web.button("Registrar técnico")):
        expect(control).to_be_in_viewport(ratio=1)
    page.keyboard.press("Escape")

    def tab_to(button: str) -> None:
        for _ in range(10):
            page.keyboard.press("Tab")
            if web.button(button).evaluate("(item) => item === document.activeElement"):
                break
        expect(web.button(button)).to_be_focused()
        expect(web.button(button)).to_be_in_viewport(ratio=1)

    web.button(operator.name).press("Enter")
    expect(web.heading(operator.name)).to_be_focused()
    tab_to("Desactivar cuenta")
    page.keyboard.press("Enter")
    expect(web.heading("¿Desactivar esta cuenta?")).to_be_focused()
    for text in ("Se cerrarán las sesiones abiertas", "Su contraseña dejará de funcionar."):
        expect(web.panel.get_by_text(text)).to_be_in_viewport(ratio=1)
    for data in ("Número de usuario", "Nombre", "Usuario", "Rol"):
        expect(web.detail(data)).to_be_in_viewport(ratio=1)
    for button in ("Cancelar", "Desactivar cuenta"):
        expect(web.button(button)).to_be_in_viewport(ratio=1)
    tab_to("Desactivar cuenta")
    page.keyboard.press("Enter")

    expect(web.panel.get_by_role("status")).to_have_text(DEACTIVATED)
    expect(web.panel.get_by_role("status")).to_be_in_viewport(ratio=1)
    expect(web.heading(operator.name)).to_be_focused()
    assert page.evaluate("document.documentElement.scrollWidth") <= width
    assert not find_account(server, operator.name).is_active

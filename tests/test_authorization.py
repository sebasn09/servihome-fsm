"""Tests for the permissions of each role.

There are two different situations for a technician:

- With the synthetic user of these tests (`act_as`), the check of the session is replaced, and the
  permissions reject the request with 403. It only exists in the tests.
- With the real check of the session, a technician cannot sign in or use a session, and gets 401.
"""

import secrets
from collections import Counter
from collections.abc import Callable, Iterator
from datetime import timedelta

import pytest
from fastapi import APIRouter, Depends, FastAPI
from httpx import ASGITransport, AsyncClient, Response
from sqlalchemy import Engine, MetaData, select
from sqlalchemy.orm import Session
from test_auth import DOCUMENTATION, PUBLIC

from app.api.authorization import OPERATION_PERMISSIONS, authorize
from app.api.dependencies import require_user
from app.core.config import Settings
from app.core.security import hash_token
from app.main import app, create_app
from app.models import Customer, ServiceOrder, User, UserCredential, UserSession
from app.models.base import utc_now
from app.services import permissions
from app.services.auth import SignedInUser

pytestmark = pytest.mark.anyio

Operation = tuple[str, str]
ActAs = Callable[[str], None]

ORIGIN = "http://127.0.0.1:8000"
ADMINISTRATIVE = {"administrator", "administrative_operator"}
# Approved matrix. It is written here again, so that a change in the application is detected.
EXPECTED: dict[Operation, tuple[str, set[str]]] = {
    ("POST", "/customers"): ("customers.register", ADMINISTRATIVE),
    ("GET", "/customers"): ("customers.consult", ADMINISTRATIVE),
    ("GET", "/customers/{customer_id}"): ("customers.consult", ADMINISTRATIVE),
    ("POST", "/orders"): ("orders.create", ADMINISTRATIVE),
    ("GET", "/orders"): ("orders.consult_all", ADMINISTRATIVE),
    ("GET", "/orders/{order_id}"): ("orders.consult_all", ADMINISTRATIVE),
    ("POST", "/users"): ("accounts.create", ADMINISTRATIVE),
    ("GET", "/users"): ("accounts.consult", ADMINISTRATIVE),
    ("GET", "/users/{user_id}"): ("accounts.consult", ADMINISTRATIVE),
    ("PUT", "/users/{user_id}/state"): ("accounts.change_state", ADMINISTRATIVE),
    ("PUT", "/users/{user_id}/role"): ("accounts.change_role", {"administrator"}),
}
ROLES = [
    "administrator",
    "administrative_operator",
    "field_technician",
    "unknown",
    "",
    "ADMINISTRATOR",
]
# They need a session, but not a permission. Any new one needs approval.
SESSION_ONLY = {("GET", "/auth/session")}
SECRET = "Beatriz Inventada"
# IDs of the synthetic users. The `saved` fixture creates the ones that can make changes, with a session,
# because the changes check it again. The others are always rejected before.
ACTOR_IDS = {"administrator": 2, "administrative_operator": 3}
# A role can only be changed in an administrative account.
ROLE_CHANGE = ("PUT", "/users/{user_id}/role")
ROLE_CHANGE_ID = "4"


def synthetic_user(role: str) -> SignedInUser:
    return SignedInUser(
        id=ACTOR_IDS.get(role, 999),
        username="synthetic",
        name="Synthetic User",
        role=role,
        session_hash=f"synthetic-{role}",
    )


@pytest.fixture
def act_as() -> Iterator[ActAs]:
    """Replace the check of the session, only in this test, with a synthetic user of a role."""

    def replace(role: str) -> None:
        app.dependency_overrides[require_user] = lambda: synthetic_user(role)

    yield replace
    app.dependency_overrides.pop(require_user, None)


@pytest.fixture
def saved(engine: Engine) -> None:
    """A fictional customer, an order and a technician, all with the ID 1, and other accounts."""
    now = utc_now()
    with Session(engine) as session, session.begin():
        customer = Customer(name=SECRET, phone="000-7777", email=None)
        order = ServiceOrder(
            customer=customer,
            order_number="SRV-00001",
            customer_name=SECRET,
            contact_phone="000-7777",
            municipality="Municipio Ficticio",
            original_address="Calle 1",
            normalized_address="Cll 1",
            service_category="plumbing",
            description="Descripción inventada",
            priority="normal",
            status="pending",
        )
        session.add(order)
        session.add(User(id=1, name=SECRET, role="field_technician", is_active=True))
        for role, user_id in ACTOR_IDS.items():
            user = User(id=user_id, name="Synthetic User", role=role, is_active=True)
            session.add(
                UserCredential(user=user, username=f"synthetic-{user_id}", password_hash="test")
            )
            session.add(
                UserSession(
                    user=user,
                    token_hash=f"synthetic-{role}",
                    last_activity_at=now,
                    expires_at=now + timedelta(hours=1),
                )
            )
        other = User(name=SECRET, role="administrative_operator", is_active=True)
        other.id = int(ROLE_CHANGE_ID)
        session.add(other)


def read_database(engine: Engine) -> dict[str, list[tuple]]:
    metadata = MetaData()
    metadata.reflect(engine)
    with engine.connect() as connection:
        return {
            table.name: [tuple(row) for row in connection.execute(select(table))]
            for table in metadata.sorted_tables
        }


def list_operations(application: FastAPI) -> list[Operation]:
    """Every method and complete path, without the public ones. It keeps the repeated ones."""
    routes = []
    for route in application.routes:
        router = getattr(route, "original_router", None)
        routes += router.routes if router else [route]
    operations = [
        (method, route.path)
        for route in routes
        for method in sorted(getattr(route, "methods", None) or {"MOUNT"})
        if route.path not in DOCUMENTATION
    ]
    return [item for item in operations if item not in PUBLIC | {("MOUNT", "/static")}]


def valid_body(operation: Operation) -> dict[str, object] | None:
    return {
        ("POST", "/customers"): {"name": "Ana Ficticia", "phone": "000-0001"},
        ("POST", "/orders"): {
            "customer_id": 1,
            "municipality": "Municipio Ficticio",
            "original_address": "Calle 2",
            "service_category": "other",
            "description": "Descripción inventada",
            "priority": "low",
        },
        ("POST", "/users"): {"name": "Técnico Ficticio"},
        ("PUT", "/users/{user_id}/state"): {"is_active": False},
        ROLE_CHANGE: {"role": "administrator"},
    }.get(operation)


async def call(
    client: AsyncClient, operation: Operation, record_id: str | None = None
) -> Response:
    method, path = operation
    record_id = record_id or (ROLE_CHANGE_ID if operation == ROLE_CHANGE else "1")
    address = path
    for parameter in ("{customer_id}", "{order_id}", "{user_id}"):
        address = address.replace(parameter, record_id)
    return await client.request(method, address, json=valid_body(operation))


async def find_bypasses(client: AsyncClient, application: FastAPI) -> set[Operation]:
    """Operations that do not reject a signed-in user without permissions. There must be none."""
    application.dependency_overrides[require_user] = lambda: synthetic_user("field_technician")
    try:
        return {
            operation
            for operation in set(list_operations(application)) - SESSION_ONLY
            if (await call(client, operation)).status_code != 403
        }
    finally:
        application.dependency_overrides.pop(require_user)


def test_every_operation_declares_its_permission() -> None:
    """TC-011-01: the table has the eleven operations with data, and there are no others."""
    operations = list_operations(app)

    assert [item for item, times in Counter(operations).items() if times > 1] == []
    assert len(EXPECTED) == 11
    assert set(operations) == set(EXPECTED) | SESSION_ONLY
    assert OPERATION_PERMISSIONS == {item: name for item, (name, _) in EXPECTED.items()}


async def test_every_operation_enforces_its_permission(
    anonymous_client: AsyncClient, saved: None
) -> None:
    """TC-011-02: having an entry in the table is not enough: every operation really rejects."""
    assert await find_bypasses(anonymous_client, app) == set()


async def test_bypasses_are_detected(monkeypatch: pytest.MonkeyPatch) -> None:
    """TC-011-03: the previous test fails for endpoints that skip the check, even with an entry."""
    application = create_app(Settings())
    checked = APIRouter(dependencies=[Depends(authorize)])
    only_session = APIRouter(dependencies=[Depends(require_user)])
    open_router = APIRouter()
    for router, path in (
        (checked, "/checked"),
        (only_session, "/only-session"),
        (open_router, "/open"),
    ):
        router.add_api_route(path, lambda: {"data": SECRET}, methods=["GET"])
        application.include_router(router)
        entry = ("GET", path)
        monkeypatch.setitem(OPERATION_PERMISSIONS, entry, permissions.Permission.CREATE_ORDERS)

    transport = ASGITransport(app=application)
    async with AsyncClient(
        transport=transport, base_url=ORIGIN, headers={"Origin": ORIGIN}
    ) as client:
        bypasses = await find_bypasses(client, application)
    assert bypasses == {("GET", "/only-session"), ("GET", "/open")}


@pytest.mark.parametrize("operation", EXPECTED, ids=" ".join)
async def test_undeclared_operation_is_denied(
    anonymous_client: AsyncClient,
    saved: None,
    act_as: ActAs,
    monkeypatch: pytest.MonkeyPatch,
    operation: Operation,
) -> None:
    """TC-011-04: without an entry in the table, an operation is rejected for every role."""
    monkeypatch.delitem(OPERATION_PERMISSIONS, operation)

    for role in ROLES:
        act_as(role)
        response = await call(anonymous_client, operation)
        assert (response.status_code, response.json()) == (403, {"detail": "Not allowed"}), role


@pytest.mark.parametrize("role", ROLES)
@pytest.mark.parametrize("operation", EXPECTED, ids=" ".join)
async def test_permission_matrix(
    anonymous_client: AsyncClient, saved: None, act_as: ActAs, operation: Operation, role: str
) -> None:
    """TC-011-05: each role can do exactly what the matrix allows, without using the interface."""
    act_as(role)

    response = await call(anonymous_client, operation)

    if role in EXPECTED[operation][1]:
        assert response.status_code == (201 if operation[0] == "POST" else 200)
    else:
        assert (response.status_code, response.json()) == (403, {"detail": "Not allowed"})


@pytest.mark.parametrize("operation", EXPECTED, ids=" ".join)
async def test_operations_use_their_own_permission(
    anonymous_client: AsyncClient,
    saved: None,
    act_as: ActAs,
    monkeypatch: pytest.MonkeyPatch,
    operation: Operation,
) -> None:
    """TC-011-06: another permission is not enough, even for an administrator."""
    needed = EXPECTED[operation][0]
    act_as("administrator")

    for permission in permissions.Permission:
        monkeypatch.setitem(permissions.PERMISSIONS, "administrator", frozenset({permission}))
        response = await call(anonymous_client, operation)
        assert (response.status_code != 403) == (permission == needed), permission


async def test_denied_requests_reveal_and_change_nothing(
    anonymous_client: AsyncClient, saved: None, act_as: ActAs, engine: Engine
) -> None:
    """TC-011-07: the response is the same for any data or ID, and nothing is saved."""
    before = read_database(engine)
    act_as("field_technician")

    responses = [
        await call(anonymous_client, operation, record_id)
        for operation in EXPECTED
        for record_id in ("1", "999", "0", "x", "9" * 30)
    ]
    for path in ("/customers", "/orders", "/users"):
        for body in ({}, {"name": ""}, {"customer_id": 999}, {"unknown": SECRET}, []):
            responses.append(await anonymous_client.post(path, json=body))
    responses.append(await anonymous_client.get("/customers", params={"search": SECRET}))

    assert {(item.status_code, item.text) for item in responses} == {
        (403, '{"detail":"Not allowed"}')
    }
    assert {item.headers["cache-control"] for item in responses} == {"no-store"}
    assert read_database(engine) == before


@pytest.mark.parametrize("role", ["field_technician", "unknown"])
async def test_real_session_of_an_unsupported_role(
    anonymous_client: AsyncClient, engine: Engine, saved: None, act_as: ActAs, role: str
) -> None:
    """TC-011-08: without the synthetic user, the same role gets 401, even with a saved session."""
    token = secrets.token_urlsafe(32)
    now = utc_now()
    with Session(engine) as session, session.begin():
        user = User(name="Luis Inventado", role=role, is_active=True)
        session.add(UserCredential(user=user, username="luis.inventado", password_hash="test"))
        session.add(
            UserSession(
                user=user,
                token_hash=hash_token(token),
                last_activity_at=now,
                expires_at=now + timedelta(hours=1),
            )
        )
    anonymous_client.cookies.set("servihome_session", token)

    for operation in [*EXPECTED, *SESSION_ONLY]:
        response = await call(anonymous_client, operation)
        assert (response.status_code, response.json()) == (401, {"detail": "Not authenticated"})

    act_as(role)
    for operation in EXPECTED:
        assert (await call(anonymous_client, operation)).status_code == 403

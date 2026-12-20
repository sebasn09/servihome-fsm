"""Tests for service order creation and lookup. All the data is fictional."""

import asyncio
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from typing import Any

import pytest
from httpx import AsyncClient
from sqlalchemy import Engine, event, func, select
from sqlalchemy.orm import Session

from app.models import Customer, ServiceOrder
from app.schemas.order import OrderCreate
from app.services.orders import create_order

pytestmark = pytest.mark.anyio

CUSTOMER = {"name": "Ana Ficticia", "phone": "000-0001", "email": "ana@example.com"}
ORDER = {
    "customer_id": 1,
    "municipality": "Municipio Ficticio",
    "original_address": "Calle 0 # 0-00",
    "address_complement": "Apto 000",
    "service_category": "plumbing",
    "description": "Problema ficticio",
    "priority": "normal",
    "additional_notes": "Nota ficticia",
}
OPTIONAL_TEXT = ["address_complement", "additional_notes"]
REQUIRED_TEXT = ["municipality", "original_address", "description"]
EMPTY_AT_CREATION = [
    "technician_id",
    "scheduled_date",
    "scheduled_start_time",
    "estimated_duration",
    "completion_notes",
]


@pytest.fixture
def customer_id(engine: Engine) -> int:
    """ID of a customer saved in the isolated database."""
    with Session(engine) as session, session.begin():
        customer = Customer(**CUSTOMER)
        session.add(customer)
        session.flush()
        return customer.id


async def create(client: AsyncClient, customer_id: int, **values: Any) -> dict[str, Any]:
    response = await client.post("/orders", json=ORDER | {"customer_id": customer_id} | values)
    assert response.status_code == 201, response.text
    return response.json()


def count_orders(engine: Engine) -> int:
    with Session(engine) as session:
        return session.scalar(select(func.count()).select_from(ServiceOrder)) or 0


async def test_order_is_created_and_persisted(
    client: AsyncClient, engine: Engine, customer_id: int
) -> None:
    """TC-001-01: an order is created with the information that was entered, and saved."""
    order = await create(client, customer_id)

    assert order.keys() == {column.name for column in ServiceOrder.__table__.columns}
    assert {field: order[field] for field in ORDER} == ORDER | {"customer_id": customer_id}
    with Session(engine) as session:
        saved = session.get_one(ServiceOrder, order["id"])
        assert {field: getattr(saved, field) for field in ORDER} == {
            field: order[field] for field in ORDER
        }
        assert saved.order_number == order["order_number"]


async def test_new_order_is_pending_and_unassigned(client: AsyncClient, customer_id: int) -> None:
    """TC-001-02: a new order is pending, without technician, schedule or completion notes."""
    order = await create(client, customer_id)

    assert order["status"] == "pending"
    assert {field: order[field] for field in EMPTY_AT_CREATION} == dict.fromkeys(EMPTY_AT_CREATION)


async def test_customer_information_is_copied(
    client: AsyncClient, engine: Engine, customer_id: int
) -> None:
    """TC-001-03: the order keeps its own copy of the contact information."""
    order = await create(client, customer_id)
    copy = (order["customer_name"], order["contact_phone"], order["contact_email"])
    assert copy == tuple(CUSTOMER.values())

    with Session(engine) as session, session.begin():
        customer = session.get_one(Customer, customer_id)
        assert (customer.name, customer.phone, customer.email) == copy
        customer.name, customer.phone, customer.email = "Otro Nombre", "000-9999", None

    assert (await client.get(f"/orders/{order['id']}")).json() == order


async def test_customer_without_email(client: AsyncClient, engine: Engine) -> None:
    """TC-001-04: the email of the order is empty when the customer has none."""
    with Session(engine) as session, session.begin():
        session.add(Customer(id=7, name="Luis Inventado", phone="000-0002"))

    assert (await create(client, 7))["contact_email"] is None


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("id", 500),
        ("order_number", "SRV-99999"),
        ("status", "completed"),
        ("customer_name", "Nombre Falso"),
        ("contact_phone", "999"),
        ("contact_email", "falso@example.com"),
        ("normalized_address", "Falsa"),
        ("technician_id", 1),
        ("scheduled_date", "2030-01-01"),
        ("scheduled_start_time", "08:00"),
        ("estimated_duration", 60),
        ("completion_notes", "Falsa"),
        ("created_at", "2000-01-01T00:00:00Z"),
        ("updated_at", "2000-01-01T00:00:00Z"),
        ("status", None),
        ("unknown_field", "x"),
        ("Priority", "low"),
    ],
)
async def test_other_fields_are_rejected(
    client: AsyncClient, engine: Engine, customer_id: int, field: str, value: Any
) -> None:
    """TC-001-05: fields that the backend controls, and unknown ones, are rejected."""
    response = await client.post("/orders", json=ORDER | {"customer_id": customer_id, field: value})

    assert response.status_code == 422
    errors = [(error["type"], error["loc"]) for error in response.json()["detail"]]
    assert errors == [("extra_forbidden", ["body", field])]
    assert count_orders(engine) == 0


def test_creation_contract_has_the_approved_fields() -> None:
    """TC-001-11: the creation contract only has the eight approved fields."""
    assert OrderCreate.model_fields.keys() == ORDER.keys()


async def test_orders_are_listed_by_id(client: AsyncClient, customer_id: int) -> None:
    """TC-001-06: the list is empty at first, and then contains every order by ID."""
    response = await client.get("/orders")
    assert response.status_code == 200
    assert response.json() == []

    orders = [await create(client, customer_id, description=text) for text in ("b", "a", "c")]

    assert (await client.get("/orders")).json() == orders
    assert orders == sorted(orders, key=lambda order: order["id"])


async def test_order_is_retrieved_by_id(client: AsyncClient, customer_id: int) -> None:
    """TC-001-07: each order can be retrieved by its ID."""
    await create(client, customer_id)
    second = await create(client, customer_id, priority="urgent")

    response = await client.get(f"/orders/{second['id']}")

    assert response.status_code == 200
    assert response.json() == second


@pytest.mark.parametrize("order_id", [999, 0, -1, -(2**63), 2**63 - 1])
async def test_unknown_order_returns_404(
    client: AsyncClient, customer_id: int, order_id: int
) -> None:
    """TC-001-08: an order that does not exist is not found, including the limits of the range."""
    await create(client, customer_id)

    response = await client.get(f"/orders/{order_id}")

    assert response.status_code == 404
    assert response.json() == {"detail": "Order not found"}


@pytest.mark.parametrize("order_id", ["abc", str(-(2**63) - 1), str(2**63)])
async def test_invalid_order_id_is_rejected(client: AsyncClient, order_id: str) -> None:
    """TC-001-09: an ID that is not an integer, or that SQLite cannot store, is rejected."""
    assert (await client.get(f"/orders/{order_id}")).status_code == 422


@pytest.mark.parametrize("field", [field for field in ORDER if field not in OPTIONAL_TEXT])
@pytest.mark.parametrize("value", ["missing", None])
async def test_mandatory_field_is_required(
    client: AsyncClient, engine: Engine, customer_id: int, field: str, value: str | None
) -> None:
    """TC-002-01: without a mandatory field, nothing is saved and the field is identified."""
    data = ORDER | {"customer_id": customer_id, field: value}
    if value == "missing":
        del data[field]

    response = await client.post("/orders", json=data)

    assert response.status_code == 422
    assert [error["loc"] for error in response.json()["detail"]] == [["body", field]]
    assert count_orders(engine) == 0


@pytest.mark.parametrize(
    ("field", "value"),
    [(field, value) for field in REQUIRED_TEXT for value in ("", " \t\n ")]
    + [("service_category", value) for value in ("", "unknown", "Plumbing", " plumbing ")]
    + [("priority", value) for value in ("", "unknown", "Normal", " normal ")]
    + [("customer_id", value) for value in ("1", True, 1.5, -(2**63) - 1, 2**63)],
)
async def test_invalid_value_is_rejected(
    client: AsyncClient, engine: Engine, customer_id: int, field: str, value: Any
) -> None:
    """TC-002-02: blank text, and values that are not approved or not valid, are rejected."""
    response = await client.post("/orders", json=ORDER | {"customer_id": customer_id, field: value})

    assert response.status_code == 422
    assert [error["loc"][:2] for error in response.json()["detail"]] == [["body", field]]
    assert count_orders(engine) == 0


@pytest.mark.parametrize("missing_id", [999, 0, -1, -(2**63), 2**63 - 1])
async def test_unknown_customer_returns_404(
    client: AsyncClient, engine: Engine, customer_id: int, missing_id: int
) -> None:
    """TC-002-03: an order cannot be created for a customer that does not exist."""
    response = await client.post("/orders", json=ORDER | {"customer_id": missing_id})

    assert response.status_code == 404
    assert response.json() == {"detail": "Customer not found"}
    assert count_orders(engine) == 0


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("service_category", "plumbing"),
        ("service_category", "electrical"),
        ("service_category", "appliance_repair"),
        ("service_category", "general_maintenance"),
        ("service_category", "other"),
        ("priority", "low"),
        ("priority", "normal"),
        ("priority", "high"),
        ("priority", "urgent"),
    ],
)
async def test_approved_values_are_accepted(
    client: AsyncClient, customer_id: int, field: str, value: str
) -> None:
    """TC-002-04: every approved category and priority is accepted."""
    assert (await create(client, customer_id, **{field: value}))[field] == value


@pytest.mark.parametrize("field", OPTIONAL_TEXT)
@pytest.mark.parametrize(
    ("value", "expected"),
    [("missing", None), (None, None), ("", None), (" \t ", None), ("  Torre 0 ", "Torre 0")],
)
async def test_optional_text_is_normalized(
    client: AsyncClient, customer_id: int, field: str, value: str | None, expected: str | None
) -> None:
    """TC-002-05: optional text is trimmed, and is null when it is missing or blank."""
    data = ORDER | {"customer_id": customer_id, field: value}
    if value == "missing":
        del data[field]

    response = await client.post("/orders", json=data)

    assert response.status_code == 201
    assert response.json()[field] == expected


async def test_mandatory_text_is_trimmed(client: AsyncClient, customer_id: int) -> None:
    """TC-002-06: the spaces around the municipality and description are removed."""
    order = await create(client, customer_id, municipality=" Ficticio ", description="\tFuga\n")

    assert (order["municipality"], order["description"]) == ("Ficticio", "Fuga")


async def test_original_and_normalized_addresses_are_saved(
    client: AsyncClient, customer_id: int
) -> None:
    """TC-003-09: the address is kept exactly as entered, next to its normalized version."""
    entered = "  CALLE  0 #   0-00 "
    order = await create(client, customer_id, original_address=entered)

    assert order["original_address"] == entered
    assert order["normalized_address"] == "Cll 0 # 0-00"
    assert order["municipality"] == ORDER["municipality"]
    assert order["address_complement"] == ORDER["address_complement"]


async def test_order_number_format(client: AsyncClient, engine: Engine, customer_id: int) -> None:
    """TC-004-01: order numbers have five digits, and more when they are needed."""
    first = await create(client, customer_id)
    assert first["order_number"] == "SRV-00001"

    with Session(engine) as session, session.begin():
        values = {field: value for field, value in first.items() if not field.endswith("_at")}
        session.add(ServiceOrder(**values | {"id": 99999, "order_number": "SRV-99999"}))

    assert (await create(client, customer_id))["order_number"] == "SRV-100000"


def test_concurrent_orders_have_unique_numbers(engine: Engine, customer_id: int) -> None:
    """TC-004-02: orders created at the same time from separate connections do not collide."""
    workers, orders_per_worker = 8, 5
    start = Barrier(workers)
    data = OrderCreate(**ORDER | {"customer_id": customer_id})

    def create_orders(_: int) -> list[str]:
        start.wait(timeout=10)
        numbers = []
        for _ in range(orders_per_worker):
            with Session(engine) as session:
                numbers.append(create_order(session, data).order_number)
        return numbers

    with ThreadPoolExecutor(workers) as executor:
        results = list(executor.map(create_orders, range(workers)))
    numbers = [number for result in results for number in result]

    total = workers * orders_per_worker
    assert sorted(numbers) == [f"SRV-{number:05d}" for number in range(1, total + 1)]
    assert count_orders(engine) == total


async def test_concurrent_requests_have_unique_numbers(
    client: AsyncClient, customer_id: int
) -> None:
    """TC-004-03: simultaneous API requests also receive different numbers."""
    orders = await asyncio.gather(*(create(client, customer_id) for _ in range(20)))

    assert len({order["order_number"] for order in orders}) == 20


def test_provisional_order_is_not_visible(engine: Engine, customer_id: int) -> None:
    """TC-004-04: another connection does not see the order until it is complete."""
    visible_while_creating = []
    with Session(engine) as session:

        @event.listens_for(session, "after_flush")
        def read_from_another_connection(*_: Any) -> None:
            visible_while_creating.append(count_orders(engine))

        order = create_order(session, OrderCreate(**ORDER | {"customer_id": customer_id}))
        assert order.order_number == "SRV-00001"

    # The order is written twice: to obtain its ID, and to set its number.
    assert visible_while_creating == [0, 0]
    assert count_orders(engine) == 1


@pytest.mark.parametrize("failing_write", [1, 2], ids=["insert", "number"])
def test_failed_creation_saves_nothing(
    engine: Engine, customer_id: int, failing_write: int
) -> None:
    """TC-001-10: if any step fails, no order is saved and the next one can be created."""
    data = OrderCreate(**ORDER | {"customer_id": customer_id})
    writes = 0
    with Session(engine) as session:

        @event.listens_for(session, "after_flush")
        def fail(*_: Any) -> None:
            nonlocal writes
            writes += 1
            if writes == failing_write:
                raise RuntimeError("Simulated failure")

        with pytest.raises(RuntimeError, match="Simulated failure"):
            create_order(session, data)
        assert not session.in_transaction()
    assert count_orders(engine) == 0

    with Session(engine) as session:
        assert create_order(session, data).order_number == "SRV-00001"

"""API tests for customer registration and lookup (FR-018). All the data is fictional."""

from datetime import datetime, timedelta
from typing import Any

import pytest
from httpx import AsyncClient
from sqlalchemy import Engine, event, func, select
from sqlalchemy.orm import Session

from app.models import Customer
from app.schemas.customer import CustomerCreate
from app.services.customers import register_customer

pytestmark = pytest.mark.anyio

ANA = {"name": "Ana Ficticia", "phone": "000-0001", "email": "ana@example.com"}
LUIS = {"name": "Luis Inventado", "phone": "000-0002", "email": None}


async def register(client: AsyncClient, data: dict[str, Any]) -> dict[str, Any]:
    response = await client.post("/customers", json=data)
    assert response.status_code == 201
    return response.json()


async def search_names(client: AsyncClient, search: str) -> list[str]:
    response = await client.get("/customers", params={"search": search})
    assert response.status_code == 200
    return [customer["name"] for customer in response.json()]


def count_customers(engine: Engine) -> int:
    with Session(engine) as session:
        return session.scalar(select(func.count()).select_from(Customer)) or 0


async def test_customer_is_created(client: AsyncClient) -> None:
    """TC-018-01: a customer is registered with a name, phone and email."""
    customer = await register(client, ANA)

    assert customer.keys() == {"id", "name", "phone", "email", "created_at", "updated_at"}
    assert isinstance(customer["id"], int)
    assert {field: customer[field] for field in ANA} == ANA
    assert datetime.fromisoformat(customer["created_at"]).utcoffset() == timedelta(0)


@pytest.mark.parametrize(
    "email",
    [{}, {"email": None}, {"email": ""}, {"email": "  \t "}],
    ids=["missing", "null", "empty", "only-spaces"],
)
async def test_email_is_optional(
    client: AsyncClient, engine: Engine, email: dict[str, str | None]
) -> None:
    """TC-018-02: a customer without an email is registered, and the email is stored as null."""
    customer = await register(client, {"name": "Ana Ficticia", "phone": "000-0001"} | email)

    assert customer["email"] is None
    with Session(engine) as session:
        assert session.get_one(Customer, customer["id"]).email is None


@pytest.mark.parametrize(
    ("email", "expected"),
    [("  ana@example.com\t", "ana@example.com"), (" not an email ", "not an email")],
    ids=["trimmed", "format-not-validated"],
)
async def test_email_is_trimmed(client: AsyncClient, email: str, expected: str) -> None:
    """TC-018-14: surrounding spaces are removed, without validating the email format."""
    customer = await register(client, ANA | {"email": email})

    assert customer["email"] == expected


@pytest.mark.parametrize("field", ["name", "phone"])
@pytest.mark.parametrize("value", ["missing", None, "", "  \t "])
async def test_mandatory_field_is_required(
    client: AsyncClient, engine: Engine, field: str, value: str | None
) -> None:
    """TC-018-03: without a name or phone, nothing is saved and the field is identified."""
    data = ANA | {field: value}
    if value == "missing":
        del data[field]

    response = await client.post("/customers", json=data)

    assert response.status_code == 422
    assert [error["loc"] for error in response.json()["detail"]] == [["body", field]]
    assert count_customers(engine) == 0


async def test_mandatory_fields_are_trimmed(client: AsyncClient) -> None:
    """TC-018-04: surrounding spaces are removed, and the phone is otherwise kept as text."""
    customer = await register(client, {"name": "  Ana Ficticia ", "phone": " +00 (0) 012 "})

    assert customer["name"] == "Ana Ficticia"
    assert customer["phone"] == "+00 (0) 012"


async def test_customer_is_persisted(client: AsyncClient, engine: Engine) -> None:
    """TC-018-05: a registered customer is saved in the database."""
    customer = await register(client, ANA)

    with Session(engine) as session:
        saved = session.get_one(Customer, customer["id"])
        assert (saved.name, saved.phone, saved.email) == tuple(ANA.values())


async def test_customers_are_listed(client: AsyncClient) -> None:
    """TC-018-06: the list is empty at first, and then contains every customer."""
    response = await client.get("/customers")
    assert response.status_code == 200
    assert response.json() == []

    customers = [await register(client, ANA), await register(client, LUIS)]

    assert (await client.get("/customers")).json() == customers
    assert await search_names(client, "  ") == [ANA["name"], LUIS["name"]]


@pytest.mark.parametrize(
    ("search", "expected"),
    [
        pytest.param("Fict", ["Ana Ficticia"], id="part-of-name"),
        pytest.param("ana f", ["Ana Ficticia"], id="different-case"),
        pytest.param(" Luis ", ["Luis Inventado"], id="surrounding-spaces"),
        pytest.param("0002", ["Luis Inventado"], id="part-of-phone"),
        pytest.param("000-", ["Ana Ficticia", "Luis Inventado"], id="several-matches"),
        pytest.param("Nobody", [], id="no-match"),
        pytest.param("%", [], id="percent-sign"),
        pytest.param("_", [], id="underscore"),
        pytest.param("' OR 1=1 --", [], id="sql-text"),
    ],
)
async def test_customers_are_searched(
    client: AsyncClient, search: str, expected: list[str]
) -> None:
    """TC-018-07 and TC-018-08: customers are found by part of their name or phone."""
    await register(client, ANA)
    await register(client, LUIS)

    assert await search_names(client, search) == expected


async def test_customer_is_retrieved_by_id(client: AsyncClient) -> None:
    """TC-018-09: each customer can be retrieved by its ID."""
    await register(client, ANA)
    luis = await register(client, LUIS)

    response = await client.get(f"/customers/{luis['id']}")

    assert response.status_code == 200
    assert response.json() == luis


@pytest.mark.parametrize("customer_id", [999, 0, -1, -(2**63), 2**63 - 1])
async def test_unknown_customer_returns_404(client: AsyncClient, customer_id: int) -> None:
    """TC-018-10: an ID that does not exist is not found, including the limits of the range."""
    await register(client, ANA)

    response = await client.get(f"/customers/{customer_id}")

    assert response.status_code == 404
    assert response.json() == {"detail": "Customer not found"}


@pytest.mark.parametrize("customer_id", ["abc", "-9223372036854775809", "9223372036854775808"])
async def test_invalid_customer_id_is_rejected(client: AsyncClient, customer_id: str) -> None:
    """TC-018-11: an ID that is not an integer, or that SQLite cannot store, is rejected."""
    response = await client.get(f"/customers/{customer_id}")

    assert response.status_code == 422


@pytest.mark.parametrize(
    "repeated",
    [{"name": ANA["name"]}, {"phone": ANA["phone"]}, ANA],
    ids=["same-name", "same-phone", "identical"],
)
async def test_repeated_information_creates_separate_customers(
    client: AsyncClient, repeated: dict[str, Any]
) -> None:
    """TC-018-12: customers that share information are kept separate and unchanged."""
    first = await register(client, ANA)
    second = await register(client, LUIS | repeated)

    assert first["id"] != second["id"]
    assert (await client.get("/customers")).json() == [first, second]


def test_failed_registration_saves_nothing(engine: Engine) -> None:
    """TC-018-13: if the operation fails after writing, the customer is not saved."""
    with Session(engine) as session:

        @event.listens_for(session, "after_flush")
        def fail(*_: Any) -> None:
            raise RuntimeError("Simulated failure")

        with pytest.raises(RuntimeError, match="Simulated failure"):
            register_customer(session, CustomerCreate(name="Ana Ficticia", phone="000-0001"))
        assert not session.in_transaction()

    assert count_customers(engine) == 0

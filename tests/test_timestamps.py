"""Tests for the created_at and updated_at of the records (Issue #49). All the data is fictional."""

from collections.abc import Callable
from datetime import UTC, datetime, timedelta, tzinfo
from typing import Any

import pytest
from httpx import AsyncClient
from sqlalchemy import Engine, insert, select, text
from sqlalchemy.orm import Session

from app.models import (
    AccountAction,
    AccountEvent,
    Base,
    Customer,
    OrderHistory,
    ServiceOrder,
    User,
    UserCredential,
    UserSession,
    base,
)
from app.models.base import CreatedAtMixin, TimestampMixin

START = datetime(2030, 1, 15, 12, 0, tzinfo=UTC)
STEP = timedelta(seconds=1)

# A field that can be changed in each model with both timestamps.
CHANGES = {
    Customer: {"name": "Another Fictional Customer"},
    User: {"name": "Another Fictional User"},
    UserCredential: {"password_hash": "another-test-hash"},
    ServiceOrder: {"description": "Another fictional problem"},
}
MODELS = list(CHANGES)

Insert = Callable[[Session, type[Any], list[dict[str, Any]]], object]


class FakeClock:
    """Clock that moves one step in each reading, so two readings are never the same."""

    def __init__(self, step: timedelta = STEP) -> None:
        self.step = step
        self.time = START

    def now(self, time_zone: tzinfo) -> datetime:
        self.time += self.step
        return self.time.astimezone(time_zone)


@pytest.fixture
def clock(monkeypatch: pytest.MonkeyPatch) -> FakeClock:
    """Replace the clock of the models. Request it before a client, whose session also uses it."""
    fake = FakeClock()
    monkeypatch.setattr(base, "datetime", fake)
    return fake


def make_rows(session: Session, model: type[Any], count: int) -> list[dict[str, Any]]:
    """Values without timestamps for new rows. The records that they refer to are saved."""
    if model is Customer:
        return [{"name": f"Fictional Customer {i}", "phone": "000-0000"} for i in range(count)]
    users = [{"name": f"Fictional User {i}", "role": "test", "is_active": True} for i in range(count)]
    if model is User:
        return users
    if model is UserCredential:
        saved = [User(**values) for values in users]
        session.add_all(saved)
        session.flush()
        return [
            {"user_id": user.id, "username": f"test-user-{i}", "password_hash": "test-hash"}
            for i, user in enumerate(saved)
        ]
    customer = Customer(name="Fictional Customer", phone="000-0000")
    session.add(customer)
    session.flush()
    order = {
        "customer_id": customer.id,
        "customer_name": "Fictional Customer",
        "contact_phone": "000-0000",
        "municipality": "Test Municipality",
        "original_address": "Calle 0 # 0-00",
        "normalized_address": "Cll 0 # 0-00",
        "service_category": "test-category",
        "description": "Fictional problem",
        "priority": "test-priority",
        "status": "test-status",
    }
    return [order | {"order_number": f"TEST-{i}"} for i in range(count)]


def read_timestamps(engine: Engine, model: type[Any]) -> list[tuple[datetime, datetime]]:
    """The stored created_at and updated_at of every row, without the types of the models."""
    # In these tables, rowid is the primary key, whatever its name.
    query = text(f"SELECT created_at, updated_at FROM {model.__tablename__} ORDER BY rowid")
    with engine.connect() as connection:
        return [
            (
                datetime.fromisoformat(created).replace(tzinfo=UTC),
                datetime.fromisoformat(updated).replace(tzinfo=UTC),
            )
            for created, updated in connection.execute(query)
        ]


def add_all(session: Session, model: type[Any], rows: list[dict[str, Any]]) -> None:
    session.add_all([model(**values) for values in rows])


def executemany(session: Session, model: type[Any], rows: list[dict[str, Any]]) -> None:
    session.execute(insert(model), rows)


def test_every_model_with_timestamps_is_covered() -> None:
    """TC-DB-024: a new model with timestamps must be added to these tests."""
    models = {mapper.class_ for mapper in Base.registry.mappers}

    both = {model for model in models if issubclass(model, TimestampMixin)}
    assert both == set(MODELS)
    only_created = {model for model in models if issubclass(model, CreatedAtMixin)} - both
    assert only_created == {AccountEvent, OrderHistory, UserSession}


@pytest.mark.parametrize("step", [STEP, -STEP], ids=["forward", "backward"])
@pytest.mark.parametrize("model", MODELS)
def test_new_record_has_one_instant(
    engine: Engine, clock: FakeClock, model: type[Any], step: timedelta
) -> None:
    """TC-DB-025: both timestamps are the same, also if the clock of the computer moves back."""
    clock.step = step
    with Session(engine) as session, session.begin():
        session.add(model(**make_rows(session, model, 1)[0]))

    [(created_at, updated_at)] = read_timestamps(engine, model)
    assert created_at == updated_at


@pytest.mark.parametrize("insert_rows", [add_all, executemany])
@pytest.mark.parametrize("model", MODELS)
def test_each_row_has_its_own_instant(
    engine: Engine, clock: FakeClock, model: type[Any], insert_rows: Insert
) -> None:
    """TC-DB-026: rows inserted together do not share their timestamps."""
    with Session(engine) as session, session.begin():
        rows = make_rows(session, model, 3)
        before = clock.time
        insert_rows(session, model, rows)

    expected = [before + STEP * number for number in (1, 2, 3)]
    assert read_timestamps(engine, model) == [(instant, instant) for instant in expected]


@pytest.mark.parametrize("field", ["created_at", "updated_at"])
@pytest.mark.parametrize("insert_rows", [add_all, executemany])
@pytest.mark.parametrize("model", MODELS)
def test_explicit_timestamp_is_used_in_its_row(
    engine: Engine, clock: FakeClock, model: type[Any], insert_rows: Insert, field: str
) -> None:
    """TC-DB-027: a provided timestamp is kept, and the other one of the same row copies it."""
    explicit = [START + timedelta(days=days) for days in (30, -10, 20)]
    with Session(engine) as session, session.begin():
        rows = make_rows(session, model, 3)
        insert_rows(session, model, [row | {field: day} for row, day in zip(rows, explicit)])

    assert read_timestamps(engine, model) == [(instant, instant) for instant in explicit]


@pytest.mark.parametrize("model", MODELS)
def test_only_a_real_change_moves_updated_at(
    engine: Engine, clock: FakeClock, model: type[Any]
) -> None:
    """TC-DB-028: a change keeps created_at. Saving the same values changes neither timestamp."""
    with Session(engine) as session, session.begin():
        session.add(model(**make_rows(session, model, 1)[0]))
    [(created_at, updated_at)] = read_timestamps(engine, model)
    [(field, value)] = CHANGES[model].items()

    with Session(engine) as session, session.begin():
        record = session.scalars(select(model)).one()
        setattr(record, field, getattr(record, field))
    assert read_timestamps(engine, model) == [(created_at, updated_at)]

    before = clock.time
    with Session(engine) as session, session.begin():
        setattr(session.scalars(select(model)).one(), field, value)
    assert read_timestamps(engine, model) == [(created_at, before + STEP)]


def test_records_with_only_created_at(engine: Engine, clock: FakeClock) -> None:
    """TC-DB-029: the records without updated_at use the time when each one is inserted."""
    with Session(engine) as session, session.begin():
        user = User(name="Fictional User", role="test", is_active=True)
        order = ServiceOrder(**make_rows(session, ServiceOrder, 1)[0])
        session.add_all([user, order])
        session.flush()
        records = [
            AccountEvent(account_id=user.id, action=AccountAction.CREATED),
            OrderHistory(order_id=order.id, user_id=user.id, action="test"),
            UserSession(
                user_id=user.id, token_hash="test", last_activity_at=START, expires_at=START
            ),
        ]
        for record in records:
            before = clock.time
            session.add(record)
            session.flush()
            assert record.created_at == before + STEP


@pytest.mark.anyio
@pytest.mark.parametrize(
    ("path", "body", "model"),
    [
        ("/customers", {"name": "Ana Ficticia", "phone": "000-0001"}, Customer),
        ("/users", {"name": "Luis Inventado"}, User),
    ],
)
async def test_registration_returns_one_instant(
    clock: FakeClock,
    client: AsyncClient,
    engine: Engine,
    path: str,
    body: dict[str, Any],
    model: type[Any],
) -> None:
    """TC-DB-030: the response, the list and the database have the same instant in both fields."""
    response = await client.post(path, json=body)

    assert response.status_code == 201
    record = response.json()
    assert record["created_at"] == record["updated_at"]
    assert record in (await client.get(path)).json()
    instant = datetime.fromisoformat(record["created_at"])
    assert read_timestamps(engine, model)[-1] == (instant, instant)


@pytest.mark.anyio
async def test_account_change_moves_only_updated_at(
    clock: FakeClock, client: AsyncClient, engine: Engine
) -> None:
    """TC-DB-031: a new technician is deactivated. Repeating a state changes neither timestamp."""
    account = (await client.post("/users", json={"name": "Luis Inventado"})).json()
    path = f"/users/{account['id']}/state"

    repeated = await client.put(path, json={"is_active": True})
    assert (repeated.status_code, repeated.json()) == (200, account)

    changed = await client.put(path, json={"is_active": False})
    assert changed.status_code == 200
    assert changed.json()["created_at"] == account["created_at"]
    assert changed.json()["updated_at"] > account["updated_at"]
    assert read_timestamps(engine, User)[-1] == (
        datetime.fromisoformat(account["created_at"]),
        datetime.fromisoformat(changed.json()["updated_at"]),
    )


@pytest.mark.anyio
async def test_new_order_is_not_updated_before_its_creation(
    clock: FakeClock, client: AsyncClient, engine: Engine
) -> None:
    """TC-DB-032: assigning the order number is a later change in the same transaction."""
    customer = await client.post("/customers", json={"name": "Ana Ficticia", "phone": "000-0001"})
    order = {
        "customer_id": customer.json()["id"],
        "municipality": "Test Municipality",
        "original_address": "Calle 0 # 0-00",
        "service_category": "other",
        "description": "Fictional problem",
        "priority": "low",
    }

    response = await client.post("/orders", json=order)

    assert response.status_code == 201
    created_at, updated_at = (
        datetime.fromisoformat(response.json()[field]) for field in ("created_at", "updated_at")
    )
    assert updated_at == created_at + STEP
    assert read_timestamps(engine, ServiceOrder) == [(created_at, updated_at)]

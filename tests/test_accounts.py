"""API tests for the accounts, and for the audit records of their creation.

They use real sessions. The permissions of each role are also in test_authorization.py.
"""

import secrets
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from datetime import datetime, timedelta
from typing import Any

import pytest
from alembic import command
from alembic.config import Config
from httpx import AsyncClient
from sqlalchemy import Engine, event, select
from sqlalchemy.exc import IntegrityError, OperationalError
from sqlalchemy.orm import Session
from test_authorization import read_database

from app.core.security import hash_token
from app.models import AccountEvent, User, UserCredential, UserSession
from app.models.base import utc_now

pytestmark = pytest.mark.anyio

ADMINISTRATOR = "administrator"
OPERATOR = "administrative_operator"
TECHNICIAN = "field_technician"
HASH = "test-password-hash"
PREVIOUS_REVISION = "6e27a0789fee"
FIELDS = {"id", "name", "role", "is_active", "username", "created_at", "updated_at"}
INVALID = (422, {"detail": "Invalid request"})

SignInAs = Callable[[str], int]


def save_account(engine: Engine, name: str, role: str, username: str | None = None, **values) -> int:
    with Session(engine) as session, session.begin():
        user = User(**{"name": name, "role": role, "is_active": True} | values)
        session.add(user)
        if username:
            session.add(UserCredential(user=user, username=username, password_hash=HASH))
        session.flush()
        return user.id


@pytest.fixture
def sign_in_as(anonymous_client: AsyncClient, engine: Engine) -> SignInAs:
    """Create an account with a real session, use it in the client, and return its ID."""

    def sign_in(role: str) -> int:
        user_id = save_account(engine, "Actor Ficticio", role, "test-actor")
        token, now = secrets.token_urlsafe(32), utc_now()
        with Session(engine) as session, session.begin():
            end = now + timedelta(hours=1)
            values = {"token_hash": hash_token(token), "last_activity_at": now, "expires_at": end}
            session.add(UserSession(user_id=user_id, **values))
        anonymous_client.cookies.set("servihome_session", token)
        return user_id

    return sign_in


@pytest.fixture
def others(engine: Engine) -> dict[str, int]:
    """Fictional accounts of every kind, with their IDs."""
    return {
        "administrator": save_account(engine, "Ana Ficticia", ADMINISTRATOR, "ana.ficticia"),
        "operator": save_account(engine, "Eva Ficticia", OPERATOR, "eva.ficticia"),
        "technician": save_account(engine, "Luis Inventado", TECHNICIAN),
        "inactive": save_account(engine, "Leo Inventado", TECHNICIAN, is_active=False),
        "unknown": save_account(engine, "Rol Desconocido", "unknown"),
    }


def read_events(engine: Engine) -> list[tuple[int | None, int, str]]:
    with Session(engine) as session:
        events = session.scalars(select(AccountEvent).order_by(AccountEvent.id))
        return [(item.actor_id, item.account_id, item.action) for item in events]


@contextmanager
def failing_audit(engine: Engine, statement: str) -> Iterator[None]:
    """Make the database fail when an audit record is saved, after the account was inserted."""

    def fail(_connection, cursor, sql, *_) -> None:
        if sql.startswith("INSERT INTO account_events"):
            cursor.execute(statement)

    event.listen(engine, "before_cursor_execute", fail)
    try:
        yield
    finally:
        event.remove(engine, "before_cursor_execute", fail)


async def test_administrator_sees_every_account(
    anonymous_client: AsyncClient, sign_in_as: SignInAs, others: dict[str, int]
) -> None:
    """TC-016-49: an administrator lists all the accounts in order, and can open each one."""
    actor_id = sign_in_as(ADMINISTRATOR)

    response = await anonymous_client.get("/users")

    assert response.status_code == 200
    accounts = response.json()
    assert [account["id"] for account in accounts] == [*others.values(), actor_id]
    assert [(item["name"], item["role"], item["is_active"], item["username"]) for item in accounts] == [
        ("Ana Ficticia", ADMINISTRATOR, True, "ana.ficticia"),
        ("Eva Ficticia", OPERATOR, True, "eva.ficticia"),
        ("Luis Inventado", TECHNICIAN, True, None),
        ("Leo Inventado", TECHNICIAN, False, None),
        ("Rol Desconocido", "unknown", True, None),
        ("Actor Ficticio", ADMINISTRATOR, True, "test-actor"),
    ]
    for account in accounts:
        assert account.keys() == FIELDS
        detail = await anonymous_client.get(f"/users/{account['id']}")
        assert (detail.status_code, detail.json()) == (200, account)


async def test_operator_only_sees_technicians(
    anonymous_client: AsyncClient, sign_in_as: SignInAs, others: dict[str, int]
) -> None:
    """TC-016-50: an operator lists and opens technicians, also inactive ones, and nobody else."""
    sign_in_as(OPERATOR)

    response = await anonymous_client.get("/users")

    assert response.status_code == 200
    assert [account["id"] for account in response.json()] == [
        others["technician"],
        others["inactive"],
    ]
    for hidden in ("Ana", "Eva", "Desconocido", "Actor", "ficticia"):
        assert hidden not in response.text
    for account in response.json():
        detail = await anonymous_client.get(f"/users/{account['id']}")
        assert (detail.status_code, detail.json()) == (200, account)


async def test_hidden_accounts_look_missing(
    anonymous_client: AsyncClient, sign_in_as: SignInAs, others: dict[str, int]
) -> None:
    """TC-016-51: for an operator, a hidden account and a missing one have the same response."""
    own_id = sign_in_as(OPERATOR)
    hidden = [others["administrator"], others["operator"], others["unknown"], own_id]
    missing = [999, 0, -1, 2**63 - 1, -(2**63)]

    responses = [await anonymous_client.get(f"/users/{item}") for item in hidden + missing]

    assert {item.status_code for item in responses} == {404}
    assert {item.text for item in responses} == {'{"detail":"User not found"}'}
    assert len({tuple(sorted(item.headers.items())) for item in responses}) == 1


async def test_missing_account(anonymous_client: AsyncClient, sign_in_as: SignInAs) -> None:
    """TC-016-52: a missing account gets 404 for an administrator, and an invalid ID gets 422."""
    sign_in_as(ADMINISTRATOR)

    response = await anonymous_client.get("/users/999")
    assert (response.status_code, response.json()) == (404, {"detail": "User not found"})
    for user_id in ("texto-inventado", "1.5", str(2**63)):
        response = await anonymous_client.get(f"/users/{user_id}")
        assert (response.status_code, response.json()) == INVALID


@pytest.mark.parametrize("role", [ADMINISTRATOR, OPERATOR])
async def test_technician_is_created(
    anonymous_client: AsyncClient, sign_in_as: SignInAs, engine: Engine, role: str
) -> None:
    """TC-016-53: both roles create active technicians without credentials, with one audit record."""
    actor_id = sign_in_as(role)
    before = read_database(engine)
    start = utc_now()

    response = await anonymous_client.post("/users", json={"name": "  Técnico Ñandú  "})

    assert response.status_code == 201
    account = response.json()
    assert account.keys() == FIELDS
    expected = {"name": "Técnico Ñandú", "role": TECHNICIAN, "is_active": True, "username": None}
    assert {name: account[name] for name in expected} == expected
    assert datetime.fromisoformat(account["created_at"]).utcoffset() == timedelta(0)
    assert (await anonymous_client.get(f"/users/{account['id']}")).json() == account

    assert read_events(engine) == [(actor_id, account["id"], "created")]
    with Session(engine) as session:
        assert start <= session.scalars(select(AccountEvent)).one().created_at <= utc_now()
    after = read_database(engine)
    # Only an account and its audit record were added.
    assert after["users"][:-1] == before["users"]
    changed = {name for name in before if after[name] != before[name]}
    assert changed == {"users", "account_events"}


async def test_created_technician_cannot_sign_in(
    anonymous_client: AsyncClient, sign_in_as: SignInAs, engine: Engine
) -> None:
    """TC-016-54: the new account has no credentials, so no username or password works."""
    sign_in_as(ADMINISTRATOR)
    account = (await anonymous_client.post("/users", json={"name": "tecnico.ficticio"})).json()
    anonymous_client.cookies.clear()

    with Session(engine) as session:
        assert session.get(UserCredential, account["id"]) is None
    for username in ("tecnico.ficticio", str(account["id"]).zfill(3)):
        for password in ("", "tecnico.ficticio", secrets.token_urlsafe(20)):
            data = {"username": username, "password": password}
            response = await anonymous_client.post("/auth/login", json=data)
            assert (response.status_code, response.json()) == (401, {"detail": "Invalid credentials"})


async def test_names_can_be_repeated(
    anonymous_client: AsyncClient, sign_in_as: SignInAs, engine: Engine
) -> None:
    """TC-016-55: two technicians can have the same name, and each one has its own audit record."""
    actor_id = sign_in_as(OPERATOR)

    responses = [await anonymous_client.post("/users", json={"name": "Luis"}) for _ in range(2)]

    assert [item.status_code for item in responses] == [201, 201]
    first, second = (item.json()["id"] for item in responses)
    assert first != second
    assert read_events(engine) == [(actor_id, first, "created"), (actor_id, second, "created")]


@pytest.mark.parametrize("role", [ADMINISTRATOR, OPERATOR])
@pytest.mark.parametrize(
    "body",
    [
        pytest.param({}, id="empty"),
        pytest.param({"name": ""}, id="empty-name"),
        pytest.param({"name": "  \t "}, id="only-spaces"),
        pytest.param({"name": None}, id="null-name"),
        pytest.param({"name": 5}, id="number"),
        pytest.param([], id="list"),
        *(
            pytest.param({"name": "Valor Inventado", field: value}, id=field)
            for field, value in {
                "role": ADMINISTRATOR,
                "is_active": False,
                "id": 77,
                "actor_id": 1,
                "username": "valor.inventado",
                "password": "valor-secreto-inventado",
                "created_at": "2020-01-01T00:00:00Z",
            }.items()
        ),
    ],
)
async def test_invalid_account_is_rejected(
    anonymous_client: AsyncClient, sign_in_as: SignInAs, engine: Engine, role: str, body: Any
) -> None:
    """TC-016-56: only the name is accepted. Nothing is saved, and the response repeats no value."""
    sign_in_as(role)
    before = read_database(engine)

    response = await anonymous_client.post("/users", json=body)

    assert (response.status_code, response.json()) == INVALID
    assert read_database(engine) == before


@pytest.mark.parametrize(
    ("statement", "error", "message"),
    [
        pytest.param(
            "INSERT INTO missing_table VALUES (1)",
            OperationalError,
            "no such table: missing_table",
            id="operational",
        ),
        pytest.param(
            "INSERT INTO account_events (account_id, action, created_at) VALUES (999, 'created', 0)",
            IntegrityError,
            "FOREIGN KEY constraint failed",
            id="integrity",
        ),
    ],
)
async def test_failed_audit_undoes_the_account(
    anonymous_client: AsyncClient,
    sign_in_as: SignInAs,
    engine: Engine,
    statement: str,
    error: type[Exception],
    message: str,
) -> None:
    """TC-016-57: if the audit record cannot be saved, the account is not saved either."""
    sign_in_as(ADMINISTRATOR)
    before = read_database(engine)

    with failing_audit(engine, statement), pytest.raises(error, match=message):
        await anonymous_client.post("/users", json={"name": "Técnico Ficticio"})

    assert read_database(engine) == before
    response = await anonymous_client.post("/users", json={"name": "Técnico Ficticio"})
    assert response.status_code == 201
    assert len(read_events(engine)) == 1


async def test_unreadable_account_is_not_saved(
    anonymous_client: AsyncClient,
    sign_in_as: SignInAs,
    engine: Engine,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """TC-016-63: if the new account cannot be read, neither it nor its audit record is saved."""
    sign_in_as(ADMINISTRATOR)
    before = read_database(engine)
    monkeypatch.setattr("app.repositories.accounts.get", lambda *_, **__: None)

    with pytest.raises(RuntimeError, match="created account was not found"):
        await anonymous_client.post("/users", json={"name": "Técnico Ficticio"})

    assert read_database(engine) == before


async def test_creation_needs_the_audit_table(
    anonymous_client: AsyncClient, sign_in_as: SignInAs, engine: Engine, alembic_config: Config
) -> None:
    """TC-016-58: before the migration, accounts can be consulted, but creating one saves nothing."""
    command.downgrade(alembic_config, PREVIOUS_REVISION)
    actor_id = sign_in_as(ADMINISTRATOR)
    before = read_database(engine)
    assert "account_events" not in before

    with pytest.raises(OperationalError, match="no such table: account_events"):
        await anonymous_client.post("/users", json={"name": "Técnico Ficticio"})

    assert read_database(engine) == before
    response = await anonymous_client.get("/users")
    assert [account["id"] for account in response.json()] == [actor_id]


async def test_responses_and_events_have_no_secrets(
    anonymous_client: AsyncClient, sign_in_as: SignInAs, engine: Engine, others: dict[str, int]
) -> None:
    """TC-016-59: hashes and tokens are not in the responses or in the audit records."""
    sign_in_as(ADMINISTRATOR)
    token = anonymous_client.cookies["servihome_session"]

    created = await anonymous_client.post("/users", json={"name": "Técnico Ficticio"})
    responses = [created, await anonymous_client.get("/users")]
    responses += [await anonymous_client.get(f"/users/{user_id}") for user_id in others.values()]

    events = str(read_database(engine)["account_events"])
    for secret in (HASH, token, hash_token(token)):
        assert all(secret not in item.text + str(item.headers) for item in responses)
        assert secret not in events
    assert set(AccountEvent.__table__.columns.keys()) == {
        "id",
        "actor_id",
        "account_id",
        "action",
        "created_at",
    }

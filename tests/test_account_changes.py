"""Tests for the changes of state and role: rules, transactions and simultaneous operations.

The tests with run_together() are deterministic: they fail if the lock is removed. The one with many
administrators only adds load, because the order of its threads is not controlled.
"""

import secrets
import sqlite3
from collections.abc import Callable, Iterator
from contextlib import closing, contextmanager
from datetime import timedelta
from threading import Barrier, Event, Thread, current_thread
from typing import Any

import pytest
from httpx import AsyncClient
from sqlalchemy import Engine, delete, event, select, text, update
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session
from test_accounts import (
    ADMINISTRATOR,
    HASH,
    INVALID,
    OPERATOR,
    TECHNICIAN,
    SignInAs,
    read_events,
    save_account,
    sign_in_as,
)
from test_authorization import read_database

from app.core.security import hash_password, hash_token, unmatchable_hash
from app.models import Customer, OrderHistory, ServiceOrder, User, UserCredential, UserSession
from app.models.base import utc_now
from app.services import accounts, auth
from app.services.auth import SignedInUser

pytestmark = [pytest.mark.anyio, pytest.mark.usefixtures("fast_hashing")]

NOT_FOUND = (404, {"detail": "User not found"})
OWN_ACCOUNT = (409, {"detail": "Your own account cannot be changed"})
OTHER_ROLE = (409, {"detail": "The role of this account cannot be changed"})
NO_SESSION = (401, {"detail": "Not authenticated"})
BUSY = (503, {"detail": "Database busy"})
# Seconds. Longer than the five that SQLite waits for the lock.
MAX_WAIT = 15

Change = Callable[[Session, SignedInUser, int], object]


def deactivate(session: Session, actor: SignedInUser, user_id: int) -> object:
    return accounts.change_state(session, actor, user_id, is_active=False)


def reactivate(session: Session, actor: SignedInUser, user_id: int) -> object:
    return accounts.change_state(session, actor, user_id, is_active=True)


def demote(session: Session, actor: SignedInUser, user_id: int) -> object:
    return accounts.change_role(session, actor, user_id, role=OPERATOR)


def add_session(engine: Engine, user_id: int, token: str) -> None:
    now = utc_now()
    with Session(engine) as session, session.begin():
        values = {"last_activity_at": now, "expires_at": now + timedelta(hours=1)}
        session.add(UserSession(user_id=user_id, token_hash=hash_token(token), **values))


def save_actor(engine: Engine, username: str, role: str = ADMINISTRATOR) -> SignedInUser:
    """An account with a real session, as the application receives it after checking the cookie."""
    user_id = save_account(engine, "Actor Ficticio", role, username)
    add_session(engine, user_id, username)
    with Session(engine) as session:
        active = auth.get_active_session(session, username)
    assert active is not None
    return active.user


def read_account(engine: Engine, user_id: int) -> tuple[bool, str, str | None, int]:
    """State, role, password hash and number of sessions."""
    with Session(engine) as session:
        user = session.get_one(User, user_id)
        credential = session.get(UserCredential, user_id)
        sessions = session.scalars(select(UserSession).filter_by(user_id=user_id)).all()
        password_hash = credential.password_hash if credential else None
        return user.is_active, user.role, password_hash, len(sessions)


def count_active_administrators(engine: Engine) -> int:
    with Session(engine) as session:
        return len(session.scalars(select(User).filter_by(role=ADMINISTRATOR, is_active=True)).all())


async def put(client: AsyncClient, user_id: object, body: Any) -> tuple[int, Any]:
    """Send a change of state or role, according to the body."""
    path = "role" if "role" in body else "state"
    response = await client.put(f"/users/{user_id}/{path}", json=body)
    return response.status_code, response.json()


@contextmanager
def before_statement(engine: Engine, start: str, action: Callable[[Any], None]) -> Iterator[None]:
    """Do something once, just before the first statement with that start."""
    pending = [action]

    def listener(_connection, cursor, sql, *_) -> None:
        if pending and sql.startswith(start):
            pending.pop()(cursor)

    event.listen(engine, "before_cursor_execute", listener)
    try:
        yield
    finally:
        event.remove(engine, "before_cursor_execute", listener)
    assert not pending, f"Nothing executed {start}"


@pytest.mark.parametrize("role", [ADMINISTRATOR, OPERATOR, TECHNICIAN])
async def test_administrator_changes_the_state(
    anonymous_client: AsyncClient,
    sign_in_as: SignInAs,
    engine: Engine,
    role: str,
) -> None:
    """TC-016-67: an administrator deactivates and reactivates any other account."""
    username = None if role == TECHNICIAN else "eva.ficticia"
    user_id = save_account(engine, "Eva Ficticia", role, username)
    actor_id = sign_in_as(ADMINISTRATOR)
    expected_hash = username and unmatchable_hash()
    before = (await anonymous_client.get(f"/users/{user_id}")).json()

    for is_active, action in ((False, "deactivated"), (True, "reactivated")):
        # Neither an open session nor a password from the previous state can continue.
        add_session(engine, user_id, action)
        with Session(engine) as session, session.begin():
            session.execute(update(UserCredential).filter_by(user_id=user_id).values(password_hash=HASH))

        status, account = await put(anonymous_client, user_id, {"is_active": is_active})

        assert status == 200
        assert account["updated_at"] > before["updated_at"]
        assert account == before | {"is_active": is_active, "updated_at": account["updated_at"]}
        assert read_account(engine, user_id) == (is_active, role, expected_hash, 0)
        assert read_events(engine)[-1] == (actor_id, user_id, action)
    assert len(read_events(engine)) == 2
    # The session of the actor continues.
    assert read_account(engine, actor_id) == (True, ADMINISTRATOR, HASH, 1)


async def test_operator_changes_technicians_only(
    anonymous_client: AsyncClient,
    sign_in_as: SignInAs,
    engine: Engine,
) -> None:
    """TC-016-68: for an operator, the other accounts and their own look missing, and do not change."""
    technician = save_account(engine, "Luis Inventado", TECHNICIAN)
    hidden = [
        save_account(engine, "Ana Ficticia", ADMINISTRATOR, "ana.ficticia"),
        save_account(engine, "Eva Ficticia", OPERATOR, "eva.ficticia"),
        save_account(engine, "Rol Desconocido", "unknown"),
        sign_in_as(OPERATOR),
    ]
    before = read_database(engine)

    for user_id in [*hidden, 999, 0, -1, 2**63 - 1]:
        for is_active in (True, False):
            assert await put(anonymous_client, user_id, {"is_active": is_active}) == NOT_FOUND
    for user_id in [*hidden, technician, 999]:
        response = await put(anonymous_client, user_id, {"role": ADMINISTRATOR})
        assert response == (403, {"detail": "Not allowed"})
    assert read_database(engine) == before

    for is_active in (False, True):
        assert (await put(anonymous_client, technician, {"is_active": is_active}))[0] == 200
    actions = [(hidden[-1], technician, item) for item in ("deactivated", "reactivated")]
    assert read_events(engine) == actions


@pytest.mark.parametrize("is_active", [True, False])
async def test_role_changes(
    anonymous_client: AsyncClient,
    sign_in_as: SignInAs,
    engine: Engine,
    is_active: bool,
) -> None:
    """TC-016-69: a role change ends the sessions, and keeps the state and the password hash.

    An inactive account stays inactive, with the credentials that were already invalid.
    """
    password_hash = HASH if is_active else unmatchable_hash()
    user_id = save_account(engine, "Eva Ficticia", OPERATOR, "eva.ficticia", is_active=is_active)
    with Session(engine) as session, session.begin():
        session.get_one(UserCredential, user_id).password_hash = password_hash
    actor_id = sign_in_as(ADMINISTRATOR)

    for role in (ADMINISTRATOR, OPERATOR):
        add_session(engine, user_id, role)

        status, account = await put(anonymous_client, user_id, {"role": role})

        assert (status, account["role"], account["is_active"]) == (200, role, is_active)
        assert read_account(engine, user_id) == (is_active, role, password_hash, 0)
        assert read_events(engine)[-1] == (actor_id, user_id, f"changed_to_{role}")
    assert len(read_events(engine)) == 2


async def test_inactive_account_after_a_role_change(
    anonymous_client: AsyncClient,
    sign_in_as: SignInAs,
    engine: Engine,
) -> None:
    """TC-016-70: a reactivation after a role change still needs a new password."""
    user_id = save_account(engine, "Eva Ficticia", OPERATOR, "eva.ficticia")
    sign_in_as(ADMINISTRATOR)
    await put(anonymous_client, user_id, {"is_active": False})
    await put(anonymous_client, user_id, {"role": ADMINISTRATOR})
    with Session(engine) as session:
        auth.reset_password(session, username="eva.ficticia", password=secrets.token_urlsafe(20))
    add_session(engine, user_id, "old")

    assert (await put(anonymous_client, user_id, {"is_active": True}))[0] == 200

    assert read_account(engine, user_id) == (True, ADMINISTRATOR, unmatchable_hash(), 0)


async def test_password_after_a_reactivation(
    anonymous_client: AsyncClient,
    sign_in_as: SignInAs,
    engine: Engine,
) -> None:
    """TC-016-71: only a password set after the reactivation allows signing in."""
    passwords = [secrets.token_urlsafe(20) for _ in range(3)]
    user_id = save_account(engine, "Eva Ficticia", OPERATOR, "eva.ficticia")
    with Session(engine) as session, session.begin():
        session.get_one(UserCredential, user_id).password_hash = hash_password(passwords[0])
    sign_in_as(ADMINISTRATOR)
    administrator = anonymous_client.cookies["servihome_session"]

    async def sign_in(password: str) -> int:
        anonymous_client.cookies.clear()
        data = {"username": "eva.ficticia", "password": password}
        status = (await anonymous_client.post("/auth/login", json=data)).status_code
        anonymous_client.cookies.clear()
        anonymous_client.cookies.set("servihome_session", administrator)
        return status

    def reset(password: str) -> None:
        with Session(engine) as session:
            auth.reset_password(session, username="eva.ficticia", password=password)

    assert await sign_in(passwords[0]) == 200
    await put(anonymous_client, user_id, {"is_active": False})
    assert await sign_in(passwords[0]) == 401
    reset(passwords[1])
    assert await sign_in(passwords[1]) == 401
    await put(anonymous_client, user_id, {"is_active": True})
    assert [await sign_in(password) for password in passwords[:2]] == [401, 401]
    reset(passwords[2])
    assert await sign_in(passwords[2]) == 200


async def test_repeated_changes_do_nothing(
    anonymous_client: AsyncClient,
    sign_in_as: SignInAs,
    engine: Engine,
) -> None:
    """TC-016-72: repeating the state or role keeps every value, such as updated_at and the sessions."""
    active = save_account(engine, "Eva Ficticia", OPERATOR, "eva.ficticia")
    inactive = save_account(engine, "Ana Ficticia", ADMINISTRATOR, "ana.ficticia", is_active=False)
    for user_id in (active, inactive):
        add_session(engine, user_id, str(user_id))
    sign_in_as(ADMINISTRATOR)
    before = read_database(engine)

    for user_id, is_active, role in ((active, True, OPERATOR), (inactive, False, ADMINISTRATOR)):
        expected = (await anonymous_client.get(f"/users/{user_id}")).json()
        for body in ({"is_active": is_active}, {"role": role}):
            assert await put(anonymous_client, user_id, body) == (200, expected)

    assert read_database(engine) == before


async def test_rejected_changes(
    anonymous_client: AsyncClient,
    sign_in_as: SignInAs,
    engine: Engine,
) -> None:
    """TC-016-73: an administrator cannot change their own account, or the role of a technician."""
    technician = save_account(engine, "Luis Inventado", TECHNICIAN)
    unknown = save_account(engine, "Rol Desconocido", "unknown")
    actor_id = sign_in_as(ADMINISTRATOR)
    before = read_database(engine)

    for body in (
        {"is_active": False},
        {"is_active": True},
        {"role": OPERATOR},
        {"role": ADMINISTRATOR},
    ):
        assert await put(anonymous_client, actor_id, body) == OWN_ACCOUNT
        assert await put(anonymous_client, 999, body) == NOT_FOUND
    for role in (ADMINISTRATOR, OPERATOR):
        assert await put(anonymous_client, technician, {"role": role}) == OTHER_ROLE
        assert await put(anonymous_client, unknown, {"role": role}) == OTHER_ROLE

    assert read_database(engine) == before


@pytest.mark.parametrize(
    ("path", "body"),
    [
        *(("state", {"is_active": value}) for value in (None, 0, 1, "true", "valor-inventado")),
        *(("role", {"role": value}) for value in (None, "", TECHNICIAN, "ADMINISTRATOR", 1)),
        ("state", {}),
        ("role", {}),
        ("state", []),
        ("state", {"is_active": False, "role": OPERATOR}),
        ("role", {"role": OPERATOR, "password": "valor-secreto-inventado"}),
    ],
)
async def test_invalid_changes(
    anonymous_client: AsyncClient,
    sign_in_as: SignInAs,
    engine: Engine,
    path: str,
    body: Any,
) -> None:
    """TC-016-74: other values and fields are rejected without repeating them."""
    user_id = save_account(engine, "Eva Ficticia", OPERATOR, "eva.ficticia")
    sign_in_as(ADMINISTRATOR)
    before = read_database(engine)

    response = await anonymous_client.put(f"/users/{user_id}/{path}", json=body)

    assert (response.status_code, response.json()) == INVALID
    assert read_database(engine) == before


async def test_orders_of_a_technician_do_not_change(
    anonymous_client: AsyncClient,
    sign_in_as: SignInAs,
    engine: Engine,
) -> None:
    """TC-016-75: the assigned orders and their history are the same after each change of state."""
    technician = save_account(engine, "Luis Inventado", TECHNICIAN)
    with Session(engine) as session, session.begin():
        customer = Customer(name="Beatriz Inventada", phone="000-7777")
        for number, status in enumerate(("assigned", "in_progress", "completed")):
            order = ServiceOrder(
                customer=customer,
                technician_id=technician,
                order_number=f"TEST-{number}",
                customer_name=customer.name,
                contact_phone=customer.phone,
                municipality="Municipio Ficticio",
                original_address="Calle 1",
                normalized_address="Cll 1",
                service_category="plumbing",
                description="Descripción inventada",
                priority="normal",
                status=status,
            )
            session.add(OrderHistory(service_order=order, user_id=technician, action="test"))
    sign_in_as(OPERATOR)
    before = read_database(engine)
    assert (len(before["service_orders"]), len(before["order_history"])) == (3, 3)

    for is_active in (False, True):
        assert (await put(anonymous_client, technician, {"is_active": is_active}))[0] == 200
        after = read_database(engine)
        changed = {name for name in before if after[name] != before[name]}
        assert changed == {"users", "account_events"}


STEPS = ["UPDATE users", "DELETE FROM user_sessions", "INSERT INTO account_events", "last reading"]


@pytest.mark.parametrize(
    ("body", "statement"),
    [
        *(({"is_active": False}, step) for step in [*STEPS, "UPDATE user_credentials"]),
        *(({"is_active": True}, step) for step in [*STEPS, "UPDATE user_credentials"]),
        # A role change does not modify the credentials.
        *(({"role": ADMINISTRATOR}, step) for step in STEPS),
    ],
    ids=str,
)
async def test_failed_change_is_undone(
    anonymous_client: AsyncClient,
    sign_in_as: SignInAs,
    engine: Engine,
    body: dict[str, Any],
    statement: str,
) -> None:
    """TC-016-76: a failure in any step undoes all of them, and the connection still works."""
    is_active = not body.get("is_active", False)
    user_id = save_account(engine, "Eva Ficticia", OPERATOR, "eva.ficticia", is_active=is_active)
    add_session(engine, user_id, "eva")
    sign_in_as(ADMINISTRATOR)
    before = read_database(engine)

    def fail(cursor: Any) -> None:
        cursor.execute("INSERT INTO missing_table VALUES (1)")

    if statement == "last reading":
        # Every change is already made. A failed commit is in the tests of the busy database.
        failure = after_event_is_saved(engine, "SELECT", fail)
    else:
        failure = before_statement(engine, statement, fail)
    # The error is not about a locked database, so it is not converted to a 503.
    with failure, pytest.raises(OperationalError, match="no such table: missing_table"):
        await put(anonymous_client, user_id, body)

    assert read_database(engine) == before
    assert engine.pool.checkedout() == 0
    assert (await put(anonymous_client, user_id, body))[0] == 200
    assert len(read_events(engine)) == 1


@contextmanager
def after_event_is_saved(
    engine: Engine, start: str, action: Callable[[Any], None]
) -> Iterator[None]:
    """Do something in the first statement with that start after the audit record is saved."""
    saved = []

    def listener(_connection, cursor, sql, *_) -> None:
        if sql.startswith("INSERT INTO account_events"):
            saved.append(True)
        elif saved and sql.startswith(start):
            action(cursor)

    event.listen(engine, "before_cursor_execute", listener)
    try:
        yield
    finally:
        event.remove(engine, "before_cursor_execute", listener)
    assert saved


@pytest.mark.parametrize("change", [deactivate, demote])
def test_last_administrator_is_protected(
    engine: Engine, monkeypatch: pytest.MonkeyPatch, change: Change
) -> None:
    """TC-016-77: the last active administrator cannot be changed, even if the actor were not one.

    The check of the session prevents this situation, so it is only removed in this test.
    """
    last = save_account(engine, "Ana Ficticia", ADMINISTRATOR, "ana.ficticia")
    inactive = save_account(engine, "Eva Ficticia", ADMINISTRATOR, "eva.ficticia", is_active=False)
    save_account(engine, "Olga Ficticia", OPERATOR, "olga.ficticia")
    actor = SignedInUser(id=999, username="none", name="None", role=ADMINISTRATOR)
    monkeypatch.setattr(accounts, "check_session", lambda *_: None)
    before = read_database(engine)

    with Session(engine) as session:
        with pytest.raises(accounts.AccountConflictError, match="last active administrator"):
            change(session, actor, last)
    assert read_database(engine) == before

    # An inactive administrator is not the last active one, so it is not protected.
    monkeypatch.setattr(accounts.accounts, "add_event", lambda *_, **__: None)
    with Session(engine) as session:
        demote(session, actor, inactive)
    assert read_account(engine, inactive)[:2] == (False, OPERATOR)


def end_access(engine: Engine, how: str, actor: SignedInUser, other: SignedInUser) -> None:
    """End the session of the actor in another connection."""
    with Session(engine) as session:
        if how in ("deactivated", "deactivated-and-reactivated"):
            deactivate(session, other, actor.id)
            if how != "deactivated":
                reactivate(session, other, actor.id)
        elif how == "demoted":
            demote(session, other, actor.id)
        elif how == "reset":
            password = secrets.token_urlsafe(20)
            auth.reset_password(session, username=actor.username, password=password)
        elif how == "signed-out":
            auth.sign_out(session, actor.username)
        elif how == "expired":
            with session.begin():
                session.execute(
                    update(UserSession).filter_by(user_id=actor.id).values(expires_at=utc_now())
                )
        else:
            # SQLite can give the ID of a deleted session to a new one.
            with session.begin():
                old = session.scalars(select(UserSession).filter_by(user_id=actor.id)).one()
                values = {
                    "id": old.id,
                    "user_id": actor.id,
                    "token_hash": "new",
                    "last_activity_at": old.last_activity_at,
                    "expires_at": old.expires_at,
                }
                session.execute(delete(UserSession).filter_by(id=old.id))
                session.expunge_all()
                session.add(UserSession(**values))


@pytest.mark.parametrize("operation", ["create", "state", "role"])
@pytest.mark.parametrize(
    "how",
    [
        "deactivated",
        "deactivated-and-reactivated",
        "demoted",
        "reset",
        "signed-out",
        "expired",
        "replaced",
    ],
)
async def test_actor_loses_access_during_the_request(
    anonymous_client: AsyncClient, engine: Engine, how: str, operation: str
) -> None:
    """TC-016-78: the change is rejected if the session ended after the request was accepted."""
    actor, other = save_actor(engine, "test-actor"), save_actor(engine, "test-other")
    user_id = save_account(engine, "Eva Ficticia", OPERATOR, "eva.ficticia")
    anonymous_client.cookies.set("servihome_session", actor.username)
    after = {}

    def interrupt(_cursor: Any) -> None:
        end_access(engine, how, actor, other)
        after.update(read_database(engine))

    # The request has already passed the checks of the session and the permission.
    with before_statement(engine, "BEGIN IMMEDIATE", interrupt):
        if operation == "create":
            response = await anonymous_client.post("/users", json={"name": "Técnico Ficticio"})
            result = response.status_code, response.json()
        else:
            body = {"is_active": False} if operation == "state" else {"role": ADMINISTRATOR}
            result = await put(anonymous_client, user_id, body)

    assert result == NO_SESSION
    # Only the change of the other connection was saved.
    assert read_database(engine) == after


def check_locked(engine: Engine) -> None:
    """Prove, with another connection that does not wait, that nobody else can write now."""
    with closing(sqlite3.connect(engine.url.database, timeout=0, isolation_level=None)) as probe:
        try:
            probe.execute("BEGIN IMMEDIATE")
        except sqlite3.OperationalError as error:
            assert error.sqlite_errorcode == sqlite3.SQLITE_BUSY
        else:
            raise AssertionError("The first operation does not have the lock")


def run_together(
    engine: Engine,
    first_write: str,
    first: Callable[[Session], object],
    second: Callable[[Session], object],
) -> tuple[object, object]:
    """Run two operations at the same time. Return the result of the first, and the result or error
    of the second.

    1. The first one stops just before its first write, when only an explicit lock can protect it.
    2. The second one starts, and announces that it is going to ask for the lock.
    3. Another connection proves that the first one has the lock. Then the first one continues.

    Nothing depends on the speed of the threads. MAX_WAIT only limits a test that already failed.
    """
    results: list[object] = []
    connections = {}
    arrived = Event()

    def run_second() -> None:
        try:
            with Session(engine) as session:
                results.append(second(session))
        except Exception as error:
            results.append(error)

    other = Thread(target=run_second, daemon=True)

    def note_lock_request(connection, _cursor, sql, *_) -> None:
        if sql == "BEGIN IMMEDIATE":
            connections[current_thread()] = connection.connection.dbapi_connection
            if current_thread() is other:
                arrived.set()

    def start_the_second(_cursor: Any) -> None:
        other.start()
        assert arrived.wait(MAX_WAIT), "The second operation did not ask for the lock"
        check_locked(engine)

    event.listen(engine, "before_cursor_execute", note_lock_request)
    try:
        with before_statement(engine, first_write, start_the_second):
            try:
                # Also with an error, this ends the first transaction, so the second one can finish.
                with Session(engine) as session:
                    result = first(session)
            finally:
                # Before removing any listener, because the second one could be using them.
                if other.ident is not None:
                    other.join(MAX_WAIT)
    finally:
        event.remove(engine, "before_cursor_execute", note_lock_request)
    assert not other.is_alive(), "The second operation did not finish"
    assert len({id(connection) for connection in connections.values()}) == 2
    return result, results[0]


@pytest.mark.parametrize("first", [deactivate, demote])
@pytest.mark.parametrize("second", [deactivate, demote])
def test_two_administrators_change_each_other(engine: Engine, first: Change, second: Change) -> None:
    """TC-016-79: only the first change is saved, so there is always an active administrator."""
    ana, eva = save_actor(engine, "ana.ficticia"), save_actor(engine, "eva.ficticia")

    results = run_together(
        engine,
        "UPDATE users",
        lambda session: first(session, ana, eva.id),
        lambda session: second(session, eva, ana.id),
    )

    assert results[0].id == eva.id
    assert isinstance(results[1], auth.SessionEndedError)
    assert count_active_administrators(engine) == 1
    assert read_account(engine, ana.id) == (True, ADMINISTRATOR, HASH, 1)
    action = "deactivated" if first is deactivate else f"changed_to_{OPERATOR}"
    assert read_events(engine) == [(ana.id, eva.id, action)]


@pytest.mark.parametrize("change", [deactivate, demote])
def test_many_simultaneous_administrators(engine: Engine, change: Change) -> None:
    """TC-016-80: with everyone changing the next one at once, an active administrator remains.

    It is a load test. It can pass without the lock, which the tests with run_together() detect.
    """
    actors = [save_actor(engine, f"admin-{number}") for number in range(6)]
    results: list[object] = []
    barrier = Barrier(len(actors), timeout=MAX_WAIT)

    def attempt(position: int) -> None:
        try:
            barrier.wait()
            with Session(engine) as session:
                results.append(change(session, actors[position], actors[position - 1].id))
        except Exception as error:
            results.append(error)

    threads = [
        Thread(target=attempt, args=(position,), daemon=True) for position in range(len(actors))
    ]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(2 * MAX_WAIT)

    assert not any(thread.is_alive() for thread in threads)
    errors = [item for item in results if isinstance(item, Exception)]
    assert len(results) == len(actors)
    assert all(isinstance(item, auth.SessionEndedError) for item in errors)
    saved = len(actors) - len(errors)
    assert count_active_administrators(engine) == len(actors) - saved >= 1
    assert len(read_events(engine)) == saved


@pytest.mark.parametrize("change", [deactivate, demote])
def test_same_change_twice_at_once(engine: Engine, change: Change) -> None:
    """TC-016-81: the second request finds the change done, and adds no other audit record."""
    ana, olga = save_actor(engine, "ana.ficticia"), save_actor(engine, "olga.ficticia")
    eva = save_actor(engine, "eva.ficticia")

    results = run_together(
        engine,
        "UPDATE users",
        lambda session: change(session, ana, eva.id),
        lambda session: change(session, olga, eva.id),
    )

    assert results[0] == results[1]
    assert [(actor, account) for actor, account, _ in read_events(engine)] == [(ana.id, eva.id)]


@pytest.mark.parametrize("change", [deactivate, reactivate])
@pytest.mark.parametrize("reset_first", [True, False])
def test_reset_during_a_change_of_state(
    engine: Engine, monkeypatch: pytest.MonkeyPatch, change: Change, reset_first: bool
) -> None:
    """TC-016-82: a password set before the change stops working. One set afterwards is kept."""
    ana = save_actor(engine, "ana.ficticia")
    is_active = change is deactivate
    eva = save_account(engine, "Eva Ficticia", OPERATOR, "eva.ficticia", is_active=is_active)
    monkeypatch.setattr(auth, "hash_password", lambda _: "new-hash")
    operations = [
        lambda session: auth.reset_password(
            session, username="eva.ficticia", password="frase inventada larga"
        ),
        lambda session: change(session, ana, eva),
    ]
    actions = ["password_reset", "deactivated" if is_active else "reactivated"]
    if not reset_first:
        operations.reverse()
        actions.reverse()

    # First write of each operation. A later one would already have a lock from the previous write.
    first_write = "UPDATE user_credentials" if reset_first else "UPDATE users"
    results = run_together(engine, first_write, *operations)

    assert not any(isinstance(item, Exception) for item in results)
    expected = unmatchable_hash() if reset_first else "new-hash"
    assert read_account(engine, eva) == (not is_active, OPERATOR, expected, 0)
    assert [action for *_, action in read_events(engine)] == actions


@pytest.fixture
def no_waiting(engine: Engine) -> Iterator[None]:
    """Fail at once if the database is locked, instead of after the normal five seconds."""

    def do_not_wait(connection, _record, _proxy) -> None:
        connection.execute("PRAGMA busy_timeout = 0")

    event.listen(engine, "checkout", do_not_wait)
    yield
    event.remove(engine, "checkout", do_not_wait)


REQUESTS = [
    ("POST", "/users", {"name": "Técnico Ficticio"}, 201),
    ("PUT", "/users/{id}/state", {"is_active": False}, 200),
    ("PUT", "/users/{id}/role", {"role": ADMINISTRATOR}, 200),
]


@pytest.mark.parametrize(("method", "path", "body", "success"), REQUESTS)
@pytest.mark.parametrize("lock", ["writer", "reader"])
async def test_busy_database(
    anonymous_client: AsyncClient,
    sign_in_as: SignInAs,
    engine: Engine,
    no_waiting: None,
    lock: str,
    method: str,
    path: str,
    body: dict[str, Any],
    success: int,
) -> None:
    """TC-016-83: if the lock cannot be obtained, the response is 503 and nothing is saved.

    Another writer prevents the start of the transaction. A long reading prevents the commit.
    """
    user_id = save_account(engine, "Eva Ficticia", OPERATOR, "eva.ficticia")
    add_session(engine, user_id, "eva")
    sign_in_as(ADMINISTRATOR)
    before = read_database(engine)
    address = path.replace("{id}", str(user_id))

    with Session(engine) as other:
        other.execute(text("BEGIN IMMEDIATE" if lock == "writer" else "BEGIN"))
        other.execute(text("SELECT count(*) FROM users"))
        response = await anonymous_client.request(method, address, json=body)

    assert (response.status_code, response.json()) == BUSY
    assert response.headers["cache-control"] == "no-store"
    assert read_database(engine) == before
    assert engine.pool.checkedout() == 0
    # The same request works later, with the same connections.
    response = await anonymous_client.request(method, address, json=body)
    assert response.status_code == success
    assert len(read_events(engine)) == 1


def test_normal_wait_for_the_lock(engine: Engine) -> None:
    """TC-016-84: without the change of the previous test, a write waits up to five seconds."""
    with engine.connect() as connection:
        assert connection.scalar(text("PRAGMA busy_timeout")) == 5000

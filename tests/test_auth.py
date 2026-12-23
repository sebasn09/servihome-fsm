"""Tests for sessions and the authentication endpoints. Passwords are random in every run."""

import logging
import secrets
from datetime import UTC, datetime, timedelta
from pathlib import Path
from threading import Barrier, Event, Thread

import pytest
from httpx import AsyncClient, Response
from sqlalchemy import Engine, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.main import app
from app.models import Customer, User, UserCredential, UserSession
from app.services import auth, login_limits, permissions
from app.services.login_limits import MAX_ATTEMPTS, WINDOW, LoginLimits, TooManyAttemptsError

pytestmark = [pytest.mark.anyio, pytest.mark.usefixtures("fast_hashing")]

USERNAME = "ana.ficticia"
COOKIE = "servihome_session"
# Endpoints that work without a session. Any new one needs approval.
PUBLIC = {
    ("GET", "/"),
    ("GET", "/health"),
    ("POST", "/auth/login"),
    ("POST", "/auth/logout"),
}
DOCUMENTATION = {"/docs", "/docs/oauth2-redirect", "/redoc", "/openapi.json"}


class Clock:
    """Time that only changes when the test says so."""

    def __init__(self) -> None:
        self.now = datetime(2030, 1, 15, 12, 0, tzinfo=UTC)

    def __call__(self) -> datetime:
        return self.now

    def advance(self, **values: float) -> None:
        self.now += timedelta(**values)


@pytest.fixture
def clock(monkeypatch: pytest.MonkeyPatch) -> Clock:
    clock = Clock()
    monkeypatch.setattr(auth, "utc_now", clock)
    return clock


@pytest.fixture
def password(engine: Engine) -> str:
    """Password of a new administrator."""
    password = secrets.token_urlsafe(20)
    with Session(engine) as session:
        auth.create_administrator(
            session, name="Ana Ficticia", username=USERNAME, password=password
        )
    return password


async def sign_in(client: AsyncClient, password: str, username: str = USERNAME) -> Response:
    return await client.post("/auth/login", json={"username": username, "password": password})


async def get_status(client: AsyncClient, address: str = "/customers") -> int:
    return (await client.get(address)).status_code


def change_user(engine: Engine, **values: object) -> None:
    with Session(engine) as session, session.begin():
        session.execute(update(User).values(**values))


def count_sessions(engine: Engine) -> int:
    with Session(engine) as session:
        return len(session.scalars(select(UserSession)).all())


@pytest.mark.parametrize("username", [USERNAME, " Ana.FICTICIA "])
async def test_administrator_signs_in(
    anonymous_client: AsyncClient, password: str, username: str
) -> None:
    """TC-016-14: valid credentials start a session, which gives access to the data."""
    assert await get_status(anonymous_client) == 401

    response = await sign_in(anonymous_client, password, username)

    assert response.status_code == 200
    expected = {"user": {"username": USERNAME, "name": "Ana Ficticia"}, "expires_in": 1800}
    assert response.json() == expected
    assert (await anonymous_client.get("/auth/session")).json() == expected
    assert await get_status(anonymous_client) == 200
    assert await get_status(anonymous_client, "/orders") == 200


async def test_session_cookie(anonymous_client: AsyncClient, password: str) -> None:
    """TC-016-15: scripts and other sites cannot use the cookie, and each token is different."""
    cookies = [(await sign_in(anonymous_client, password)).headers["set-cookie"] for _ in range(2)]

    tokens = [cookie.split(";")[0].removeprefix(f"{COOKIE}=") for cookie in cookies]
    assert tokens[0] != tokens[1]
    assert all(len(token) == 43 for token in tokens)
    attributes = cookies[0].split("; ")[1:]
    assert sorted(attributes) == ["HttpOnly", "Path=/", "SameSite=strict"]


async def test_rejected_credentials_look_the_same(
    anonymous_client: AsyncClient, password: str, engine: Engine, monkeypatch: pytest.MonkeyPatch
) -> None:
    """TC-016-16: the response and the work done do not reveal why the credentials are rejected."""
    checks = []
    verify = auth.verify_password
    monkeypatch.setattr(
        auth, "verify_password", lambda *values: checks.append(values) or verify(*values)
    )
    wrong = secrets.token_urlsafe(20)

    responses = [
        await sign_in(anonymous_client, wrong),
        await sign_in(anonymous_client, password, "unknown.user"),
        await sign_in(anonymous_client, password, "not a username"),
    ]
    change_user(engine, is_active=False)
    responses.append(await sign_in(anonymous_client, password))
    change_user(engine, is_active=True, role="field_technician")
    responses.append(await sign_in(anonymous_client, password))

    assert {(item.status_code, item.text) for item in responses} == {
        (401, '{"detail":"Invalid credentials"}')
    }
    assert not any("set-cookie" in item.headers for item in responses)
    assert len(checks) == len(responses)
    assert count_sessions(engine) == 0


async def test_long_password_is_rejected_without_hashing(
    anonymous_client: AsyncClient, password: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    """TC-016-17: a password that cannot be valid is rejected in the same way, but immediately."""
    monkeypatch.setattr(auth, "verify_password", None)

    response = await sign_in(anonymous_client, "x" * 129)

    assert (response.status_code, response.json()) == (401, {"detail": "Invalid credentials"})


@pytest.mark.parametrize(
    "body",
    [
        pytest.param('{"username": "ana.ficticia", "password": ["SECRET"]}', id="type"),
        pytest.param('{"username": "ana.ficticia", "password": "SECRET', id="malformed"),
        pytest.param('{"username": "ana.ficticia", "SECRET": "x", "password": "x"}', id="field"),
        pytest.param('{"username": "ana.ficticia", "contraseña": "SECRET"}', id="missing"),
        pytest.param('{"username": "a", "password": "' + "SECRET" * 200 + '"}', id="long"),
        pytest.param("SECRET", id="text"),
    ],
)
async def test_invalid_request_is_not_repeated(anonymous_client: AsyncClient, body: str) -> None:
    """TC-N001-17: the response to an invalid sign-in request does not include what was sent."""
    response = await anonymous_client.post(
        "/auth/login", content=body.encode(), headers={"Content-Type": "application/json"}
    )

    assert (response.status_code, response.json()) == (422, {"detail": "Invalid request"})


async def test_secrets_are_not_stored_or_logged(
    anonymous_client: AsyncClient,
    password: str,
    engine: Engine,
    database_path: Path,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """TC-N001-18: the password and the token are not in the database file, the log or responses."""
    caplog.set_level(logging.DEBUG)

    response = await sign_in(anonymous_client, password)
    session = await anonymous_client.get("/auth/session")

    token = anonymous_client.cookies[COOKIE]
    stored = database_path.read_bytes()
    assert auth.hash_token(token).encode() in stored
    for secret in (password, token):
        assert secret.encode() not in stored
        assert secret not in caplog.text + response.text + session.text


def test_database_errors_hide_the_values(engine: Engine) -> None:
    """TC-N001-19: a database error does not include the values, such as a password hash."""
    with Session(engine) as session:
        for _ in range(2):
            user = User(name="Ana Ficticia", role="administrator", is_active=True)
            session.add(UserCredential(user=user, username="repeated", password_hash="test-hash"))
        with pytest.raises(IntegrityError) as error:
            session.commit()

    assert "test-hash" not in str(error.value)
    assert "hidden" in str(error.value)


def find_endpoints() -> set[tuple[str, str]]:
    """Every method and path of the application, including the ones without documentation."""
    routes = []
    for route in app.routes:
        router = getattr(route, "original_router", None)
        routes += router.routes if router else [route]
    return {
        (method, route.path)
        for route in routes
        for method in getattr(route, "methods", None) or {"MOUNT"}
        if route.path not in DOCUMENTATION and method != "HEAD"
    }


async def test_every_endpoint_needs_a_session(
    anonymous_client: AsyncClient, password: str, engine: Engine
) -> None:
    """TC-N001-20: only the approved endpoints work without a session. New ones are included."""
    endpoints = find_endpoints()
    assert PUBLIC | {("MOUNT", "/static"), ("GET", "/auth/session")} <= endpoints
    protected = endpoints - PUBLIC - {("MOUNT", "/static")}
    # Five of customers and orders are known. This detects a mistake in the search above.
    assert len(protected) >= 7

    for method, path in sorted(protected):
        address = path.replace("{customer_id}", "1").replace("{order_id}", "1")
        body = {"name": "Ana Ficticia", "phone": "000-0001"} if method == "POST" else None
        for cookies in ({}, {COOKIE: ""}, {COOKIE: secrets.token_urlsafe(32)}):
            anonymous_client.cookies = cookies
            response = await anonymous_client.request(method, address, json=body)
            assert response.status_code == 401, (method, path)
            assert response.json() == {"detail": "Not authenticated"}

    with Session(engine) as session:
        assert session.scalars(select(Customer)).all() == []


async def test_validation_without_a_session(anonymous_client: AsyncClient, engine: Engine) -> None:
    """TC-N001-21: without a session, invalid data gets 401. FastAPI reads the JSON before, so
    malformed JSON gets 422, but nothing is saved."""
    json = {"Content-Type": "application/json"}

    invalid = await anonymous_client.post("/customers", json={"name": ""})
    invalid_id = await anonymous_client.get("/customers/x")
    malformed = await anonymous_client.post("/customers", content="{", headers=json)

    assert (invalid.status_code, invalid_id.status_code, malformed.status_code) == (401, 401, 422)
    with Session(engine) as session:
        assert session.scalars(select(Customer)).all() == []


async def test_inactive_session_ends(
    anonymous_client: AsyncClient, password: str, clock: Clock
) -> None:
    """TC-016-18: a session ends after 30 minutes without activity, but not before."""
    await sign_in(anonymous_client, password)

    clock.advance(minutes=29, seconds=59)
    assert await get_status(anonymous_client) == 200
    clock.advance(minutes=29, seconds=59)
    assert await get_status(anonymous_client) == 200
    clock.advance(minutes=30)
    assert await get_status(anonymous_client) == 401
    assert await get_status(anonymous_client, "/auth/session") == 401


async def test_active_session_ends_after_twelve_hours(
    anonymous_client: AsyncClient, password: str, clock: Clock
) -> None:
    """TC-016-19: activity never extends a session to more than 12 hours."""
    await sign_in(anonymous_client, password)

    for _ in range(35):
        clock.advance(minutes=20)
        assert await get_status(anonymous_client) == 200
    clock.advance(minutes=19, seconds=59)
    assert await get_status(anonymous_client) == 200
    clock.advance(seconds=1)
    assert await get_status(anonymous_client) == 401


async def test_remaining_time_uses_the_first_limit(
    anonymous_client: AsyncClient, password: str, clock: Clock
) -> None:
    """TC-016-20: the remaining time is the shorter one, and asking for it does not extend it."""

    async def remaining() -> int:
        return (await anonymous_client.get("/auth/session")).json()["expires_in"]

    await sign_in(anonymous_client, password)
    clock.advance(minutes=10)
    assert await remaining() == 20 * 60
    clock.advance(minutes=10, milliseconds=500)
    # Rounded up, so the interface never asks before the end.
    assert await remaining() == 10 * 60

    await get_status(anonymous_client)
    assert await remaining() == 30 * 60
    for _ in range(27):
        clock.advance(minutes=25)
        await get_status(anonymous_client)
    # 11 hours and 35 minutes have passed.
    assert await remaining() == 25 * 60
    clock.advance(minutes=20)
    await get_status(anonymous_client)
    assert await remaining() == 5 * 60


async def test_activity_is_saved_once_a_minute(
    anonymous_client: AsyncClient, password: str, clock: Clock, engine: Engine
) -> None:
    """TC-016-21: frequent requests do not write in the database every time."""

    def last_activity() -> datetime:
        with Session(engine) as session:
            return session.scalars(select(UserSession.last_activity_at)).one()

    await sign_in(anonymous_client, password)
    start = clock.now
    clock.advance(seconds=59)
    await get_status(anonymous_client)
    assert last_activity() == start

    clock.advance(seconds=1)
    await get_status(anonymous_client)
    assert last_activity() == clock.now


async def test_sign_out_ends_only_that_session(
    anonymous_client: AsyncClient, password: str
) -> None:
    """TC-016-22: a token cannot be used after signing out. Other sessions continue."""
    await sign_in(anonymous_client, password)
    first = anonymous_client.cookies[COOKIE]
    anonymous_client.cookies.clear()
    await sign_in(anonymous_client, password)
    second = anonymous_client.cookies[COOKIE]

    response = await anonymous_client.post("/auth/logout")

    assert response.status_code == 204
    assert response.headers["set-cookie"].startswith(f'{COOKIE}=""; ')
    assert "Max-Age=0" in response.headers["set-cookie"]
    assert COOKIE not in anonymous_client.cookies
    for token, expected in ((second, 401), (first, 200)):
        anonymous_client.cookies = {COOKIE: token}
        assert await get_status(anonymous_client) == expected


async def test_sign_out_without_a_session(anonymous_client: AsyncClient) -> None:
    """TC-016-23: signing out can be repeated."""
    for _ in range(2):
        assert (await anonymous_client.post("/auth/logout")).status_code == 204


async def test_new_session_replaces_the_previous_one(
    anonymous_client: AsyncClient, password: str
) -> None:
    """TC-016-24: signing in again ends the session of that browser, but only if it is accepted."""
    await sign_in(anonymous_client, password)
    old = anonymous_client.cookies[COOKIE]
    assert (await sign_in(anonymous_client, "x" * 20)).status_code == 401
    assert await get_status(anonymous_client) == 200

    await sign_in(anonymous_client, password)
    assert await get_status(anonymous_client) == 200

    anonymous_client.cookies = {COOKIE: old}
    assert await get_status(anonymous_client) == 401


@pytest.mark.parametrize("change", [{"is_active": False}, {"role": "field_technician"}])
async def test_account_changes_end_the_access(
    anonymous_client: AsyncClient, password: str, engine: Engine, change: dict[str, object]
) -> None:
    """TC-016-25: an open session stops working when the user is not an active administrator."""
    await sign_in(anonymous_client, password)

    change_user(engine, **change)

    assert await get_status(anonymous_client) == 401
    assert await get_status(anonymous_client, "/auth/session") == 401


async def test_password_reset_ends_the_access(
    anonymous_client: AsyncClient, password: str, engine: Engine
) -> None:
    """TC-016-26: after a reset, neither the open sessions nor the old password work."""
    new = secrets.token_urlsafe(20)
    await sign_in(anonymous_client, password)

    with Session(engine) as session:
        auth.reset_password(session, username=USERNAME, password=new)

    assert await get_status(anonymous_client) == 401
    assert (await sign_in(anonymous_client, password)).status_code == 401
    assert (await sign_in(anonymous_client, new)).status_code == 200


@pytest.mark.parametrize("change", ["reset", "deactivate", "role"])
async def test_change_during_sign_in(
    anonymous_client: AsyncClient,
    password: str,
    engine: Engine,
    monkeypatch: pytest.MonkeyPatch,
    change: str,
) -> None:
    """TC-016-27: a change made while the password is checked prevents the session."""
    verify = auth.verify_password

    def change_after_checking(*values: str) -> bool:
        result = verify(*values)
        if change == "reset":
            with Session(engine) as session:
                new = secrets.token_urlsafe(20)
                auth.reset_password(session, username=USERNAME, password=new)
        elif change == "deactivate":
            change_user(engine, is_active=False)
        else:
            change_user(engine, role="field_technician")
        return result

    monkeypatch.setattr(auth, "verify_password", change_after_checking)

    response = await sign_in(anonymous_client, password)

    assert (response.status_code, response.json()) == (401, {"detail": "Invalid credentials"})
    assert count_sessions(engine) == 0


@pytest.fixture
def operator_password(engine: Engine) -> str:
    """Password of a new administrative operator, called `operator.ficticio`."""
    password = secrets.token_urlsafe(20)
    with Session(engine) as session:
        auth.create_operator(
            session, name="Olga Ficticia", username="operator.ficticio", password=password
        )
    return password


async def test_operator_signs_in(anonymous_client: AsyncClient, operator_password: str) -> None:
    """TC-016-38: an operator has a normal session, and can work with customers and orders."""
    response = await sign_in(anonymous_client, operator_password, "operator.ficticio")

    assert response.status_code == 200
    # The role is not part of the response.
    assert response.json() == {
        "user": {"username": "operator.ficticio", "name": "Olga Ficticia"},
        "expires_in": 1800,
    }
    customer = await anonymous_client.post(
        "/customers", json={"name": "Ana Ficticia", "phone": "000-0001"}
    )
    order = await anonymous_client.post(
        "/orders",
        json={
            "customer_id": customer.json()["id"],
            "municipality": "Municipio Ficticio",
            "original_address": "Calle 1",
            "service_category": "other",
            "description": "Descripción inventada",
            "priority": "low",
        },
    )
    assert (customer.status_code, order.status_code) == (201, 201)
    assert (await anonymous_client.get("/customers")).json() == [customer.json()]
    assert (await anonymous_client.get("/orders")).json() == [order.json()]
    assert await get_status(anonymous_client, "/customers/1") == 200
    assert await get_status(anonymous_client, "/orders/1") == 200

    assert (await anonymous_client.post("/auth/logout")).status_code == 204
    assert await get_status(anonymous_client) == 401


@pytest.mark.parametrize("role", ["field_technician", "unknown", "", "Administrator"])
async def test_unsupported_roles_look_like_a_wrong_password(
    anonymous_client: AsyncClient,
    password: str,
    engine: Engine,
    monkeypatch: pytest.MonkeyPatch,
    role: str,
) -> None:
    """TC-016-39: other roles cannot sign in, with the same response and the same password check."""
    checks = []
    verify = auth.verify_password
    monkeypatch.setattr(
        auth, "verify_password", lambda *values: checks.append(values) or verify(*values)
    )
    change_user(engine, role=role)

    right = await sign_in(anonymous_client, password)
    wrong = await sign_in(anonymous_client, "x" * 20)

    assert (right.status_code, right.text) == (wrong.status_code, wrong.text)
    assert (right.status_code, right.json()) == (401, {"detail": "Invalid credentials"})
    assert "set-cookie" not in right.headers
    assert len(checks) == 2
    assert count_sessions(engine) == 0


@pytest.mark.parametrize(
    ("before", "after"),
    [
        ("administrator", "administrative_operator"),
        ("administrative_operator", "administrator"),
        ("administrative_operator", "field_technician"),
        ("field_technician", "administrator"),
    ],
)
async def test_any_role_change_during_sign_in_prevents_the_session(
    anonymous_client: AsyncClient,
    password: str,
    engine: Engine,
    monkeypatch: pytest.MonkeyPatch,
    before: str,
    after: str,
) -> None:
    """TC-016-40: the session needs the role that was read first, even if both can sign in."""
    change_user(engine, role=before)
    verify = auth.verify_password

    def change_after_checking(*values: str) -> bool:
        result = verify(*values)
        change_user(engine, role=after)
        return result

    with monkeypatch.context() as patch:
        patch.setattr(auth, "verify_password", change_after_checking)
        response = await sign_in(anonymous_client, password)

    assert (response.status_code, response.json()) == (401, {"detail": "Invalid credentials"})
    assert count_sessions(engine) == 0
    # A new attempt uses the new role.
    expected = 401 if after == "field_technician" else 200
    assert (await sign_in(anonymous_client, password)).status_code == expected


async def test_role_changes_at_the_last_moment(
    anonymous_client: AsyncClient, password: str, engine: Engine, monkeypatch: pytest.MonkeyPatch
) -> None:
    """TC-016-41: the role is checked again in the same statement that saves the session."""
    add_session = auth.auth.add_session

    def change_before_saving(session: Session, **values: object) -> bool:
        session.execute(update(User).values(role="administrative_operator"))
        return add_session(session, **values)

    monkeypatch.setattr(auth.auth, "add_session", change_before_saving)

    assert (await sign_in(anonymous_client, password)).status_code == 401
    assert count_sessions(engine) == 0


@pytest.mark.parametrize(
    "change", [{"is_active": False}, {"role": "field_technician"}, {"role": ""}]
)
async def test_operator_loses_access_on_the_next_request(
    anonymous_client: AsyncClient,
    operator_password: str,
    engine: Engine,
    change: dict[str, object],
) -> None:
    """TC-016-42: every endpoint with data returns 401 after the change.

    The change is made directly in the database, so the session is rejected but not deleted. The
    last lines record that limitation: it works again if the change is undone.
    """
    await sign_in(anonymous_client, operator_password, "operator.ficticio")
    assert await get_status(anonymous_client) == 200

    change_user(engine, **change)

    for address in ("/customers", "/customers/1", "/orders", "/orders/1", "/auth/session"):
        assert await get_status(anonymous_client, address) == 401
    assert count_sessions(engine) == 1

    change_user(engine, is_active=True, role="administrative_operator")
    assert await get_status(anonymous_client) == 200


async def test_open_session_uses_the_current_role(
    anonymous_client: AsyncClient, password: str, engine: Engine, monkeypatch: pytest.MonkeyPatch
) -> None:
    """TC-016-43: a change between the two roles applies to the next request of an open session."""
    monkeypatch.setitem(permissions.PERMISSIONS, "administrative_operator", frozenset())
    await sign_in(anonymous_client, password)
    assert await get_status(anonymous_client) == 200

    change_user(engine, role="administrative_operator")

    assert await get_status(anonymous_client) == 403
    # The rejection does not end the session.
    assert await get_status(anonymous_client, "/auth/session") == 200


async def test_ended_sessions_are_deleted(
    anonymous_client: AsyncClient, password: str, clock: Clock, engine: Engine
) -> None:
    """TC-016-28: signing in deletes the sessions that have ended, and keeps the others."""
    for minutes in (0, 20, 15):
        clock.advance(minutes=minutes)
        anonymous_client.cookies.clear()
        await sign_in(anonymous_client, password)

    assert count_sessions(engine) == 2


@pytest.mark.parametrize("username", [USERNAME, "unknown.user", "not a username"])
async def test_repeated_attempts_are_limited(
    anonymous_client: AsyncClient, password: str, monkeypatch: pytest.MonkeyPatch, username: str
) -> None:
    """TC-016-29: the sixth attempt has to wait, also with the right password or unknown users."""
    now = 1000.0
    app.state.login_limits = LoginLimits(lambda: now)
    for _ in range(5):
        assert (await sign_in(anonymous_client, "x" * 20, username)).status_code == 401
    now += 60.5

    response = await sign_in(anonymous_client, password, username.upper())

    assert (response.status_code, response.json()) == (429, {"detail": "Too many attempts"})
    assert response.headers["retry-after"] == str(WINDOW - 60)
    assert "set-cookie" not in response.headers

    now += WINDOW - 60.5
    expected = 200 if username == USERNAME else 401
    assert (await sign_in(anonymous_client, password, username)).status_code == expected


async def test_success_clears_the_username(anonymous_client: AsyncClient, password: str) -> None:
    """TC-016-30: after signing in, the previous mistakes with that username are forgotten."""
    for _ in range(2):
        for _ in range(4):
            assert (await sign_in(anonymous_client, "x" * 20)).status_code == 401
        assert (await sign_in(anonymous_client, password)).status_code == 200


class TestLoginLimits:
    """Limits without HTTP, with a controlled clock."""

    @pytest.fixture
    def time(self) -> list[float]:
        return [0.0]

    @pytest.fixture
    def limits(self, time: list[float]) -> LoginLimits:
        return LoginLimits(lambda: time[0])

    def test_address_limit(self, limits: LoginLimits, time: list[float]) -> None:
        """TC-016-31: an address has 20 attempts, even with other usernames or after signing in."""
        for number in range(19):
            limits.start(f"user-{number}", "address")
        limits.succeed(limits.start("user-0", "address"))
        limits.start("user-20", "address")

        with pytest.raises(TooManyAttemptsError) as error:
            limits.start("user-21", "address")
        assert error.value.retry_after == WINDOW
        limits.start("user-21", "other-address")

    def test_username_is_not_blocked_for_others(self, limits: LoginLimits) -> None:
        """TC-016-32: nobody can block a username from another address."""
        for _ in range(5):
            limits.start("ana", "address")
        with pytest.raises(TooManyAttemptsError):
            limits.start("ana", "address")

        limits.start("ana", "other-address")

    def test_rejected_attempts_do_not_extend_the_wait(
        self, limits: LoginLimits, time: list[float]
    ) -> None:
        """TC-016-33: insisting does not make the wait longer, and old attempts are deleted."""
        for _ in range(5):
            limits.start("ana", "address")
        for minute in range(1, 15):
            time[0] = minute * 60
            with pytest.raises(TooManyAttemptsError) as error:
                limits.start("ana", "address")
            assert error.value.retry_after == WINDOW - minute * 60
        assert len(limits) == 5

        time[0] = WINDOW
        limits.start("ana", "address")
        assert len(limits) == 1

    def test_full_memory_keeps_the_attempts(self, limits: LoginLimits, time: list[float]) -> None:
        """TC-016-34: when the memory is full, new attempts wait. No previous one is forgotten."""
        for _ in range(5):
            limits.start("ana", "blocked-address")
        time[0] = 60
        others = [limits.start("ana", f"address-{n}") for n in range(MAX_ATTEMPTS - 5)]
        assert len(limits) == MAX_ATTEMPTS == 10_000

        # The first five attempts stop counting 15 minutes after they were made.
        for address in ("new-address", "blocked-address"):
            with pytest.raises(TooManyAttemptsError) as error:
                limits.start("ana", address)
            assert error.value.retry_after == WINDOW - 60
        assert len(limits) == MAX_ATTEMPTS

        # Signing in frees a place, but the blocked address still has to wait.
        limits.succeed(others[0])
        with pytest.raises(TooManyAttemptsError):
            limits.start("ana", "blocked-address")
        limits.start("ana", "new-address")
        with pytest.raises(TooManyAttemptsError):
            limits.start("ana", "another-address")

        time[0] = WINDOW
        limits.start("ana", "blocked-address")
        assert len(limits) == MAX_ATTEMPTS - 4

    def test_success_after_being_forgotten(self, limits: LoginLimits, time: list[float]) -> None:
        """TC-016-35: a very slow attempt can finish after it stopped counting."""
        attempt = limits.start("ana", "address")
        time[0] = WINDOW
        limits.start("luis", "address")

        limits.succeed(attempt)

        assert len(limits) == 1

    def test_simultaneous_attempts(self, limits: LoginLimits) -> None:
        """TC-016-36: attempts at the same time cannot exceed the limit."""
        barrier = Barrier(20)
        accepted = []

        def attempt() -> None:
            barrier.wait()
            try:
                accepted.append(limits.start("ana", "address"))
            except TooManyAttemptsError:
                pass

        threads = [Thread(target=attempt) for _ in range(20)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()

        assert len(accepted) == login_limits.MAX_PER_USERNAME


def test_password_checks_are_limited(
    engine: Engine, password: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    """TC-016-37: only two passwords are checked at the same time, because each uses 128 MiB."""
    pair = Barrier(2)
    third = Event()
    running, most = [], []

    def slow_check(*_: str) -> bool:
        running.append(1)
        most.append(len(running))
        if len(running) > 2:
            third.set()
        # Continues only when there are two at the same time, and gives a third one time to start.
        pair.wait(timeout=10)
        third.wait(timeout=0.2)
        running.pop()
        return False

    monkeypatch.setattr(auth, "verify_password", slow_check)

    def attempt() -> None:
        with Session(engine) as session, pytest.raises(auth.InvalidCredentialsError):
            auth.sign_in(session, username=USERNAME, password=password)

    threads = [Thread(target=attempt) for _ in range(6)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()

    assert len(most) == 6
    assert max(most) == 2

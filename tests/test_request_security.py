"""Tests for the checks of every request, in local and HTTPS modes. The addresses are fictional."""

import secrets
from collections.abc import AsyncIterator, Iterator

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import Engine, select
from sqlalchemy.orm import Session

from app.core.config import Settings, load_settings
from app.core.database import get_session
from app.main import app, create_app
from app.models import Customer, UserSession
from app.services import auth

pytestmark = [pytest.mark.anyio, pytest.mark.usefixtures("fast_hashing")]

LOCAL = "http://127.0.0.1:8000"
PUBLIC = "https://servihome.example"
CUSTOMER = {"name": "Ana Ficticia", "phone": "000-0001"}


@pytest.fixture
async def https_client(engine: Engine) -> AsyncIterator[AsyncClient]:
    """Client of another application, configured for HTTPS, from another computer."""
    https_app = create_app(Settings(public_origin=PUBLIC))

    def get_test_session() -> Iterator[Session]:
        with Session(engine) as session:
            yield session

    https_app.dependency_overrides[get_session] = get_test_session
    transport = ASGITransport(app=https_app, client=("203.0.113.5", 1234))
    async with AsyncClient(
        transport=transport, base_url=PUBLIC, headers={"Origin": PUBLIC}
    ) as client:
        yield client


@pytest.mark.parametrize(
    "origin",
    [
        pytest.param([], id="missing"),
        pytest.param(["null"], id="null"),
        pytest.param([""], id="empty"),
        pytest.param(["https://127.0.0.1:8000"], id="scheme"),
        pytest.param(["http://localhost:8000"], id="host"),
        pytest.param(["http://127.0.0.1:9000"], id="port"),
        pytest.param(["http://127.0.0.1"], id="no-port"),
        pytest.param(["http://127.0.0.1:8000/"], id="path"),
        pytest.param(["http://127.0.0.1:8000.other.example"], id="suffix"),
        pytest.param(["https://other.example"], id="other-site"),
        pytest.param([LOCAL, LOCAL], id="repeated"),
        pytest.param([f"{LOCAL}, https://other.example"], id="list"),
    ],
)
async def test_other_origins_are_rejected(
    client: AsyncClient, engine: Engine, origin: list[str]
) -> None:
    """TC-N001-22: every change needs the exact origin, including sign-in and sign-out."""
    del client.headers["Origin"]
    headers = [("Origin", value) for value in origin]

    for address, body in (
        ("/customers", CUSTOMER),
        ("/orders", {}),
        ("/auth/login", {"username": "test-admin", "password": "x" * 20}),
        ("/auth/logout", None),
        ("/unknown", None),
    ):
        response = await client.post(address, json=body, headers=headers)
        assert (response.status_code, response.json()) == (403, {"detail": "Invalid origin"})

    with Session(engine) as session:
        assert session.scalars(select(Customer)).all() == []
        assert len(session.scalars(select(UserSession)).all()) == 1


@pytest.mark.parametrize("method", ["PUT", "PATCH", "DELETE", "TRACE", "OTHER"])
async def test_other_methods_need_the_origin(client: AsyncClient, method: str) -> None:
    """TC-N001-23: future endpoints with other methods are already protected."""
    del client.headers["Origin"]

    assert (await client.request(method, "/customers")).status_code == 403


async def test_reading_does_not_need_the_origin(client: AsyncClient) -> None:
    """TC-N001-24: browsers do not send the origin when they read from the same address."""
    del client.headers["Origin"]

    assert (await client.get("/customers")).status_code == 200


@pytest.mark.parametrize("host", ["localhost", "localhost:8000", "127.0.0.1:9000"])
async def test_local_hosts_are_accepted(client: AsyncClient, host: str) -> None:
    """TC-N001-25: the application can be used with any port of this computer."""
    headers = {"Host": host, "Origin": f"http://{host}"}

    assert (await client.post("/auth/logout", headers=headers)).status_code == 204


@pytest.mark.parametrize(
    "hosts",
    [
        pytest.param(["other.example"], id="other"),
        pytest.param(["other.example:8000"], id="other-port"),
        pytest.param(["localhost.other.example"], id="suffix"),
        pytest.param(["127.0.0.1:8000@other.example"], id="user"),
        pytest.param(["0.0.0.0:8000"], id="all-addresses"),
        pytest.param([""], id="empty"),
        pytest.param(["127.0.0.1:8000", "other.example"], id="repeated"),
    ],
)
async def test_other_hosts_are_rejected(client: AsyncClient, hosts: list[str]) -> None:
    """TC-N001-26: another name that points to this computer cannot be used to read the data."""
    response = await client.get("/customers", headers=[("Host", host) for host in hosts])

    assert (response.status_code, response.json()) == (400, {"detail": "Invalid host"})


@pytest.mark.parametrize("address", ["192.168.1.20", "203.0.113.5", "::ffff:203.0.113.5", "", "x"])
async def test_other_computers_are_rejected(address: str) -> None:
    """TC-N001-27: without HTTPS, only this computer can connect, even to the health check."""
    transport = ASGITransport(app=app, client=(address, 1234))
    async with AsyncClient(transport=transport, base_url=LOCAL) as remote_client:
        for path in ("/", "/health", "/customers", "/static/js/main.js", "/docs"):
            assert (await remote_client.get(path)).status_code == 403


@pytest.mark.parametrize(
    "name",
    [
        "Forwarded",
        "X-Forwarded-For",
        "X-Forwarded-Host",
        "X-Forwarded-Proto",
        "X-Forwarded-Other",
        "X-Real-IP",
    ],
)
async def test_proxy_headers_are_rejected(
    client: AsyncClient, https_client: AsyncClient, name: str
) -> None:
    """TC-N001-28: nobody can pretend to be another address, in any mode."""
    for item in (client, https_client):
        response = await item.get("/health", headers={name: "127.0.0.1"})
        assert response.status_code == 400
        assert response.json() == {"detail": "Proxy headers are not accepted"}


async def test_response_headers(client: AsyncClient) -> None:
    """TC-N001-29: browsers do not store the data, or show the page inside another one."""
    statuses = {}
    for address in ("/customers", "/customers/999", "/customers/x", "/auth/session", "/health"):
        response = await client.get(address)
        statuses[address] = response.status_code
        assert response.headers["cache-control"] == "no-store", address
    assert statuses["/customers/999"] == 404
    rejected = await client.get("/customers", headers={"Host": "other.example"})
    assert rejected.headers["cache-control"] == "no-store"

    for address in ("/customers", "/", "/static/js/main.js", "/unknown"):
        response = await client.get(address)
        assert response.headers["x-frame-options"] == "DENY"
        assert response.headers["x-content-type-options"] == "nosniff"


async def test_https_mode(https_client: AsyncClient, engine: Engine) -> None:
    """TC-N001-30: with HTTPS, the cookie is secure and works from other computers."""
    password = secrets.token_urlsafe(20)
    with Session(engine) as session:
        auth.create_administrator(
            session, name="Ana Ficticia", username="ana.ficticia", password=password
        )

    credentials = {"username": "ana.ficticia", "password": password}
    response = await https_client.post("/auth/login", json=credentials)

    assert response.status_code == 200
    cookie, *attributes = response.headers["set-cookie"].split("; ")
    assert cookie.startswith("__Host-servihome_session=")
    assert sorted(attributes) == ["HttpOnly", "Path=/", "SameSite=strict", "Secure"]
    assert (await https_client.get("/customers")).status_code == 200

    signed_out = await https_client.post("/auth/logout")
    assert "Secure" in signed_out.headers["set-cookie"]
    assert (await https_client.get("/customers")).status_code == 401


async def test_https_mode_ignores_the_local_cookie(
    https_client: AsyncClient, client: AsyncClient
) -> None:
    """TC-N001-31: a cookie without the secure prefix is not accepted with HTTPS."""
    token = client.cookies["servihome_session"]

    https_client.cookies.set("servihome_session", token)
    assert (await https_client.get("/customers")).status_code == 401
    https_client.cookies.set("__Host-servihome_session", token)
    assert (await https_client.get("/customers")).status_code == 200


async def test_https_mode_only_accepts_its_address(https_client: AsyncClient) -> None:
    """TC-N001-32: requests without HTTPS, for another host or from another origin are rejected."""
    assert (await https_client.get("http://servihome.example/health")).status_code == 400
    for host in ("other.example", "127.0.0.1", "servihome.example:8443", "servihome.example:443"):
        assert (await https_client.get("/health", headers={"Host": host})).status_code == 400
    for origin in ("http://servihome.example", "https://other.example", LOCAL):
        response = await https_client.post("/auth/logout", headers={"Origin": origin})
        assert response.status_code == 403


async def test_documentation_is_disabled_with_https(
    client: AsyncClient, https_client: AsyncClient
) -> None:
    """TC-N001-33: the API documentation is only available on this computer."""
    for address in ("/docs", "/redoc", "/openapi.json"):
        assert (await client.get(address)).status_code == 200
        assert (await https_client.get(address)).status_code == 404


def test_settings() -> None:
    """TC-N001-34: the local mode is the default one, and the HTTPS mode needs an address."""
    assert load_settings({}) == Settings(public_origin=None)
    for origin in (PUBLIC, "https://servihome.example:8443", "https://localhost"):
        assert load_settings({"SERVIHOME_PUBLIC_ORIGIN": origin}).is_https


@pytest.mark.parametrize(
    "origin",
    [
        "",
        "http://servihome.example",
        "https://",
        "https://servihome.example/",
        "https://servihome.example/path",
        "https://servihome.example:443",
        "https://servihome.example:0",
        "https://servihome.example:99999",
        "https://user@servihome.example",
        "https://*.servihome.example",
        "https://ServiHome.example",
        "https://servihome.example\n",
        " https://servihome.example",
        "servihome.example",
        "*",
        "null",
    ],
)
def test_invalid_public_origin_stops_the_application(origin: str) -> None:
    """TC-N001-35: a mistake in the address never becomes the mode without a secure cookie."""
    with pytest.raises(ValueError, match="SERVIHOME_PUBLIC_ORIGIN"):
        load_settings({"SERVIHOME_PUBLIC_ORIGIN": origin})

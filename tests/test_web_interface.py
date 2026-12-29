"""Tests for the web interface files. Its behavior in the browser is verified manually."""

import re
from pathlib import Path

import pytest
from httpx import AsyncClient

from app.main import STATIC_DIRECTORY, app

pytestmark = pytest.mark.anyio

CODE_FILES = sorted(
    path for path in STATIC_DIRECTORY.rglob("*") if path.suffix in {".html", ".css", ".js"}
)


def relative(path: Path) -> str:
    return path.relative_to(STATIC_DIRECTORY).as_posix()


async def test_root_serves_the_interface(client: AsyncClient) -> None:
    """TC-WEB-001: the root address returns the page in Spanish."""
    response = await client.get("/")

    assert response.status_code == 200
    assert response.headers["content-type"] == "text/html; charset=utf-8"
    assert '<html lang="es">' in response.text
    assert "ServiHome FSM" in response.text


async def test_referenced_files_are_served(client: AsyncClient) -> None:
    """TC-WEB-002: every file that the page and its scripts use exists, with the right type."""
    page = (await client.get("/")).text
    pending = set(re.findall(r'(?:src|href)="(/static/[^"]+)"', page))
    served = set()
    while pending:
        address = pending.pop()
        response = await client.get(address)
        assert response.status_code == 200, address
        served.add(address)
        if address.endswith(".js"):
            assert response.headers["content-type"].startswith("text/javascript")
            imported = re.findall(r'from "\./([^"]+)"', response.text)
            pending |= {f"/static/js/{name}" for name in imported} - served
        elif address.endswith(".css"):
            assert response.headers["content-type"].startswith("text/css")
        else:
            assert response.headers["content-type"] == "image/png"

    files = {f"/static/{relative(path)}" for path in CODE_FILES if path.name != "index.html"}
    assert served == files | {"/static/images/servihome-logo.png"}


@pytest.mark.parametrize(
    "address",
    [
        "/static/",
        "/static/missing.js",
        "/static/../main.py",
        "/static/%2e%2e/main.py",
        "/static/..%2fmain.py",
        "/static/..%5cmain.py",
        "/static/../../requirements.txt",
        "/static/%2e%2e/%2e%2e/requirements.txt",
        "/static/..%5c..%5crequirements.txt",
        "/requirements.txt",
        "/servihome.db",
        "/static/servihome.db",
        "/app/main.py",
    ],
)
async def test_other_files_are_not_served(client: AsyncClient, address: str) -> None:
    """TC-WEB-003: only the files in the static directory are available."""
    assert (await client.get(address)).status_code == 404


@pytest.mark.parametrize("path", CODE_FILES, ids=relative)
def test_interface_code_is_safe(path: Path) -> None:
    """TC-WEB-004: there are no external addresses, and text is never inserted as HTML."""
    code = path.read_text(encoding="utf-8")

    assert not re.search(r"https?:|[\"'(]//", code)
    assert not re.search(r"innerHTML|outerHTML|insertAdjacentHTML|document\.write|\beval\(", code)
    assert not re.search(r"<script(?![^>]*\bsrc=)|\son\w+=\"|\sstyle=\"", code)


async def test_api_routes_are_preserved(client: AsyncClient) -> None:
    """TC-WEB-005: the interface does not replace or change the API routes."""
    routes = {path: set(operations) for path, operations in app.openapi()["paths"].items()}

    assert routes == {
        "/health": {"get"},
        "/auth/login": {"post"},
        "/auth/logout": {"post"},
        "/auth/session": {"get"},
        "/customers": {"get", "post"},
        "/customers/{customer_id}": {"get"},
        "/orders": {"get", "post"},
        "/orders/{order_id}": {"get"},
        "/users": {"get", "post"},
        "/users/{user_id}": {"get"},
        "/users/{user_id}/state": {"put"},
        "/users/{user_id}/role": {"put"},
    }
    for address in ("/health", "/customers", "/orders", "/docs"):
        assert (await client.get(address)).status_code == 200

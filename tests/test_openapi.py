"""Tests that the generated documentation of the API describes the real error responses."""

from typing import Any

import pytest
from httpx import AsyncClient
from sqlalchemy import Engine, event, text
from sqlalchemy.orm import Session

from app.main import app

pytestmark = pytest.mark.anyio

GENERAL_ERROR = {"detail": "string"}
# Endpoints whose 422 does not repeat what was sent, with an invalid request for each one.
GENERAL_422 = {
    ("POST", "/auth/login"): {"username": 5},
    ("POST", "/users"): {"name": ""},
    ("GET", "/users/{user_id}"): None,
    ("PUT", "/users/{user_id}/state"): {"is_active": "valor-inventado"},
    ("PUT", "/users/{user_id}/role"): {"role": "valor-inventado"},
}
DETAILED_422 = {
    ("POST", "/customers"): {"name": ""},
    ("GET", "/customers/{customer_id}"): None,
    ("POST", "/orders"): {},
    ("GET", "/orders/{order_id}"): None,
}
# Endpoints that lock the database, with a valid request for each one.
LOCKED = {
    ("POST", "/users"): {"name": "Técnico Ficticio"},
    ("PUT", "/users/{user_id}/state"): {"is_active": False},
    ("PUT", "/users/{user_id}/role"): {"role": "administrator"},
}


def documented_errors(status: str) -> dict[tuple[str, str], dict[str, str]]:
    """Type of each required field in the documented response of every operation with that status."""
    document = app.openapi()
    found = {}
    for path, operations in document["paths"].items():
        for method, operation in operations.items():
            if status in operation["responses"]:
                content = operation["responses"][status]["content"]["application/json"]
                name = content["schema"]["$ref"].removeprefix("#/components/schemas/")
                schema = document["components"]["schemas"][name]
                found[method.upper(), path] = {
                    field: values["type"]
                    for field, values in schema["properties"].items()
                    # The normal schema of a 422 does not mark its only field as required.
                    if field in schema.get("required", schema["properties"])
                }
    return found


def types(value: dict[str, Any]) -> dict[str, str]:
    """Types of the fields of a real response, with the names that OpenAPI uses."""
    return {name: {str: "string", list: "array"}[type(item)] for name, item in value.items()}


@pytest.mark.parametrize("operation", [*GENERAL_422, *DETAILED_422], ids=" ".join)
async def test_invalid_request_matches_its_documentation(
    client: AsyncClient, operation: tuple[str, str]
) -> None:
    """TC-API-001: the documented 422 has the same structure as the real one."""
    method, path = operation
    general = operation in GENERAL_422
    body = (GENERAL_422 if general else DETAILED_422)[operation]
    if body is None:
        path = path.split("{")[0] + "texto-inventado"

    response = await client.request(method, path.replace("{user_id}", "1"), json=body)

    assert response.status_code == 422
    assert documented_errors("422")[operation] == types(response.json())
    assert (types(response.json()) == GENERAL_ERROR) == general


def test_general_errors_are_documented() -> None:
    """TC-API-002: every endpoint with the general 422 documents it. New ones are included."""
    documented = {
        operation: fields
        for operation, fields in documented_errors("422").items()
        if operation[1].startswith(("/auth/", "/users"))
    }
    assert documented == dict.fromkeys(GENERAL_422, GENERAL_ERROR)


@pytest.mark.parametrize("operation", LOCKED, ids=" ".join)
async def test_busy_database_matches_its_documentation(
    client: AsyncClient, engine: Engine, operation: tuple[str, str]
) -> None:
    """TC-API-003: only the endpoints that lock the database document the 503, as it really is."""
    assert documented_errors("503") == dict.fromkeys(LOCKED, GENERAL_ERROR)

    def do_not_wait(connection, _record, _proxy) -> None:
        connection.execute("PRAGMA busy_timeout = 0")

    event.listen(engine, "checkout", do_not_wait)
    try:
        with Session(engine) as other, other.begin():
            other.execute(text("BEGIN IMMEDIATE"))
            method, path = operation
            address = path.replace("{user_id}", "1")
            response = await client.request(method, address, json=LOCKED[operation])
    finally:
        event.remove(engine, "checkout", do_not_wait)

    assert response.status_code == 503
    assert types(response.json()) == GENERAL_ERROR

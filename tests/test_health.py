"""Tests for the health check endpoint."""

import pytest
from httpx import AsyncClient

pytestmark = pytest.mark.anyio


async def test_health_returns_200(client: AsyncClient) -> None:
    """TC-HEALTH-001: the health check responds successfully."""
    response = await client.get("/health")

    assert response.status_code == 200


async def test_health_returns_expected_json(client: AsyncClient) -> None:
    """TC-HEALTH-002: the health check returns the expected JSON."""
    response = await client.get("/health")

    assert response.json() == {"status": "ok"}


async def test_undefined_endpoint_returns_404(client: AsyncClient) -> None:
    """TC-HEALTH-003: an undefined endpoint is not found."""
    response = await client.get("/undefined-endpoint")

    assert response.status_code == 404

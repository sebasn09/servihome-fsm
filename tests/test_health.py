"""Tests for the health check endpoint."""

from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient

from app.main import app


@pytest.fixture
def client() -> Iterator[TestClient]:
    with TestClient(app) as test_client:
        yield test_client


def test_health_returns_200(client: TestClient) -> None:
    """TC-HEALTH-001: the health check responds successfully."""
    response = client.get("/health")

    assert response.status_code == 200


def test_health_returns_expected_json(client: TestClient) -> None:
    """TC-HEALTH-002: the health check returns the expected JSON."""
    response = client.get("/health")

    assert response.json() == {"status": "ok"}


def test_undefined_endpoint_returns_404(client: TestClient) -> None:
    """TC-HEALTH-003: an undefined endpoint is not found."""
    response = client.get("/undefined-endpoint")

    assert response.status_code == 404

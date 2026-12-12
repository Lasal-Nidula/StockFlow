"""Health endpoint integration tests."""

import pytest
from fastapi.testclient import TestClient

from app import __version__


def test_health_returns_liveness_information(client: TestClient) -> None:
    response = client.get("/api/v1/health")

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["service"] == "StockFlow API"
    assert body["version"] == __version__
    assert body["timestamp"]
    assert response.headers["X-Request-ID"]


def test_health_propagates_valid_request_id(client: TestClient) -> None:
    response = client.get(
        "/api/v1/health",
        headers={"X-Request-ID": "client-request_123"},
    )

    assert response.status_code == 200
    assert response.headers["X-Request-ID"] == "client-request_123"


def test_health_replaces_invalid_request_id(client: TestClient) -> None:
    invalid_request_id = "x" * 129

    response = client.get(
        "/api/v1/health",
        headers={"X-Request-ID": invalid_request_id},
    )

    assert response.status_code == 200
    assert response.headers["X-Request-ID"] != invalid_request_id


def test_health_allows_configured_cors_origin(client: TestClient) -> None:
    response = client.get(
        "/api/v1/health",
        headers={"Origin": "http://localhost:3000"},
    )

    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == "http://localhost:3000"


def test_unknown_route_uses_error_envelope(client: TestClient) -> None:
    response = client.get("/api/v1/does-not-exist")

    assert response.status_code == 404
    body = response.json()
    assert body["error"]["code"] == "http_error"
    assert body["error"]["message"] == "Not Found"
    assert body["error"]["request_id"]


@pytest.mark.parametrize("path", ["/docs", "/redoc", "/api/v1/openapi.json"])
def test_documentation_is_available(client: TestClient, path: str) -> None:
    assert client.get(path).status_code == 200

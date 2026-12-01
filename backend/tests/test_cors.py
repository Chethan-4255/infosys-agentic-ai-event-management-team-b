"""Tests that the frontend origin is allowed to call the API from a browser."""

from __future__ import annotations

from fastapi.testclient import TestClient

from core.config import get_settings

UNKNOWN_ORIGIN = "https://not-our-frontend.example.com"


def frontend_origin() -> str:
    """Return the first origin the API is configured to allow."""
    return get_settings().cors_origins[0]


def test_preflight_from_the_frontend_is_allowed(client: TestClient) -> None:
    response = client.options(
        "/api/auth/login",
        headers={
            "Origin": frontend_origin(),
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "authorization, content-type",
        },
    )

    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == frontend_origin()
    assert "POST" in response.headers["access-control-allow-methods"]
    assert "authorization" in response.headers["access-control-allow-headers"].lower()


def test_preflight_from_an_unknown_origin_is_refused(client: TestClient) -> None:
    response = client.options(
        "/api/auth/login",
        headers={"Origin": UNKNOWN_ORIGIN, "Access-Control-Request-Method": "POST"},
    )

    assert response.status_code == 400
    assert "access-control-allow-origin" not in response.headers


def test_responses_to_the_frontend_carry_the_cors_header(client: TestClient) -> None:
    response = client.post(
        "/api/auth/register",
        json={"name": "Alice Smith", "email": "alice@example.com", "password": "S3cure!pass"},
        headers={"Origin": frontend_origin()},
    )

    assert response.status_code == 201
    assert response.headers["access-control-allow-origin"] == frontend_origin()


def test_error_responses_also_carry_the_cors_header(client: TestClient) -> None:
    """Without this the browser hides the real error and the frontend only sees a CORS failure."""
    response = client.get("/api/auth/me", headers={"Origin": frontend_origin()})

    assert response.status_code == 401
    assert response.headers["access-control-allow-origin"] == frontend_origin()


def test_unknown_origin_gets_no_cors_header_on_normal_requests(client: TestClient) -> None:
    response = client.get("/api/auth/me", headers={"Origin": UNKNOWN_ORIGIN})

    assert "access-control-allow-origin" not in response.headers

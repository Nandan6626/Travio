from fastapi import FastAPI
import httpx
from httpx import ASGITransport

from app.core.errors import register_exception_handlers
from app.core.request_id import RequestIdMiddleware


def _make_error_test_app() -> FastAPI:
    test_app = FastAPI()
    register_exception_handlers(test_app)
    test_app.add_middleware(RequestIdMiddleware)

    @test_app.get("/boom")
    async def boom():
        raise RuntimeError("secret-db-password")

    return test_app


async def test_unhandled_exception_returns_safe_500_with_request_id():
    error_app = _make_error_test_app()
    async with httpx.AsyncClient(
        transport=ASGITransport(app=error_app, raise_app_exceptions=False),
        base_url="http://testserver",
    ) as async_client:
        response = await async_client.get("/boom")

    assert response.status_code == 500
    body = response.json()
    assert body["detail"] == "Internal server error"
    assert body["request_id"]
    assert response.headers.get("x-request-id") == body["request_id"]
    assert "secret-db-password" not in response.text


async def test_request_id_echoes_safe_value_and_replaces_unsafe(
    client: httpx.AsyncClient,
):
    safe_res = await client.get(
        "/api/v1/health",
        headers={"X-Request-ID": "req-abc-123"},
    )
    assert safe_res.status_code == 200
    assert safe_res.headers.get("x-request-id") == "req-abc-123"

    long_unsafe = "a" * 200
    space_unsafe = "bad id with spaces"

    long_res = await client.get(
        "/api/v1/health",
        headers={"X-Request-ID": long_unsafe},
    )
    space_res = await client.get(
        "/api/v1/health",
        headers={"X-Request-ID": space_unsafe},
    )

    assert long_res.headers.get("x-request-id")
    assert long_res.headers.get("x-request-id") != long_unsafe
    assert space_res.headers.get("x-request-id")
    assert space_res.headers.get("x-request-id") != space_unsafe


async def test_validation_error_returns_structured_422(
    client: httpx.AsyncClient,
    make_token,
):
    token = make_token(email="val422@travio.app")
    response = await client.patch(
        "/api/v1/me",
        headers={"Authorization": f"Bearer {token}"},
        json={"currency": "inr"},
    )

    assert response.status_code == 422
    assert response.headers.get("x-request-id")
    data = response.json()
    assert data["detail"] == "Validation error"
    assert data["errors"][0]["field"] == "currency"
    assert "inr" not in response.text

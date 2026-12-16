import httpx


async def test_cors_preflight_allows_localhost_3000(client: httpx.AsyncClient):
    response = await client.options(
        "/api/v1/me",
        headers={
            "Origin": "http://localhost:3000",
            "Access-Control-Request-Method": "PATCH",
            "Access-Control-Request-Headers": "authorization,content-type",
        },
    )

    assert response.status_code == 200
    assert response.headers.get("access-control-allow-origin") == "http://localhost:3000"
    allow_headers = (response.headers.get("access-control-allow-headers") or "").lower()
    assert "authorization" in allow_headers
    assert "content-type" in allow_headers


async def test_cors_preflight_blocks_untrusted_origin(client: httpx.AsyncClient):
    response = await client.options(
        "/api/v1/me",
        headers={
            "Origin": "https://evil.com",
            "Access-Control-Request-Method": "PATCH",
            "Access-Control-Request-Headers": "authorization,content-type",
        },
    )

    assert response.headers.get("access-control-allow-origin") is None

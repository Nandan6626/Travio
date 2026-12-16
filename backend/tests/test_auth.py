import base64
import json
import time
import uuid
from cryptography.hazmat.primitives.asymmetric import ec
import httpx
import pytest

from app.core.config import get_settings
from app.core.security import verify_access_token


def _b64url(data: dict) -> str:
    raw = json.dumps(data, separators=(",", ":")).encode("utf-8")
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


def test_verify_access_token_valid_returns_claims(make_token):
    sub = str(uuid.uuid4())
    token = make_token(sub=sub, email="asha@travio.app")

    claims = verify_access_token(token)

    assert claims["sub"] == sub
    assert claims["email"] == "asha@travio.app"
    assert claims["aud"] == "authenticated"


async def test_expired_token_returns_401(client: httpx.AsyncClient, make_token):
    token = make_token(exp=int(time.time()) - 120)

    response = await client.get(
        "/api/v1/me",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 401
    assert response.json() == {"detail": "Not authenticated"}


async def test_wrong_audience_returns_401(client: httpx.AsyncClient, make_token):
    token = make_token(aud="anon")

    response = await client.get(
        "/api/v1/me",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 401
    assert response.json() == {"detail": "Not authenticated"}


async def test_wrong_issuer_returns_401(client: httpx.AsyncClient, make_token):
    token = make_token(iss="https://evil.example.com/auth/v1")

    response = await client.get(
        "/api/v1/me",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 401
    assert response.json() == {"detail": "Not authenticated"}


async def test_different_signing_key_returns_401(client: httpx.AsyncClient, make_token):
    other_key = ec.generate_private_key(ec.SECP256R1())
    token = make_token(signing_key=other_key)

    response = await client.get(
        "/api/v1/me",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 401
    assert response.json() == {"detail": "Not authenticated"}


async def test_alg_none_token_returns_401(client: httpx.AsyncClient):
    now = int(time.time())
    header = _b64url({"alg": "none", "typ": "JWT"})
    payload = _b64url(
        {
            "sub": str(uuid.uuid4()),
            "email": "attacker@travio.app",
            "aud": "authenticated",
            "iss": "https://test.supabase.co/auth/v1",
            "exp": now + 3600,
        }
    )
    unsigned_token = f"{header}.{payload}."

    response = await client.get(
        "/api/v1/me",
        headers={"Authorization": f"Bearer {unsigned_token}"},
    )

    assert response.status_code == 401
    assert response.json() == {"detail": "Not authenticated"}


async def test_hs256_rejected_when_secret_empty(client: httpx.AsyncClient, make_token):
    token = make_token(signing_key="some-random-secret-at-least-32-bytes", alg="HS256", kid=None)

    response = await client.get(
        "/api/v1/me",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 401
    assert response.json() == {"detail": "Not authenticated"}


async def test_hs256_accepted_when_secret_configured(
    client: httpx.AsyncClient,
    make_token,
    monkeypatch: pytest.MonkeyPatch,
):
    secret = "legacy-hs256-test-secret-with-32-bytes"
    monkeypatch.setenv("SUPABASE_JWT_SECRET", secret)
    get_settings.cache_clear()

    token = make_token(
        signing_key=secret,
        alg="HS256",
        kid=None,
        email="legacy@travio.app",
    )

    response = await client.get(
        "/api/v1/me",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 200
    assert response.json()["email"] == "legacy@travio.app"


async def test_missing_authorization_header_returns_401(client: httpx.AsyncClient):
    response = await client.get("/api/v1/me")

    assert response.status_code == 401
    assert response.json() == {"detail": "Not authenticated"}
    assert response.headers.get("www-authenticate") == "Bearer"

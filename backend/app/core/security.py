import logging
from urllib.error import URLError
import jwt
from jwt import PyJWKClient

from app.core.config import get_settings

logger = logging.getLogger(__name__)

_jwks_client: PyJWKClient | None = None
_jwks_client_url: str = ""


class AuthError(Exception):
    """Raised when an access token is missing, invalid, or untrusted."""


class AuthConfigError(Exception):
    """Raised when server authentication settings are not configured."""


class AuthUnavailableError(Exception):
    """Raised when the JWKS endpoint cannot be reached."""


def _get_jwks_client(jwks_url: str) -> PyJWKClient:
    """Lazily initialize and reuse a cached PyJWKClient for the JWKS URL."""
    global _jwks_client, _jwks_client_url
    if _jwks_client is None or _jwks_client_url != jwks_url:
        _jwks_client = PyJWKClient(jwks_url, cache_keys=True, lifespan=600)
        _jwks_client_url = jwks_url
    return _jwks_client


def verify_access_token(token: str) -> dict:
    """Verify a Supabase JWT and return its validated claims."""
    settings = get_settings()
    if not settings.supabase_url.strip():
        raise AuthConfigError("SUPABASE_URL is not configured")

    try:
        header = jwt.get_unverified_header(token)
    except jwt.InvalidTokenError as exc:
        raise AuthError("Malformed token header") from exc

    alg = header.get("alg")
    if not isinstance(alg, str) or alg.lower() == "none":
        raise AuthError("Disallowed or missing token algorithm")

    if alg in settings.supabase_jwt_algorithms:
        client = _get_jwks_client(settings.jwks_url)
        try:
            signing_key = client.get_signing_key_from_jwt(token)
        except jwt.PyJWKClientConnectionError as exc:
            logger.error("Failed to fetch JWKS keys: %s", exc)
            raise AuthUnavailableError("Auth temporarily unavailable") from exc
        except (URLError, OSError, TimeoutError) as exc:
            logger.error("Network error fetching JWKS keys: %s", exc)
            raise AuthUnavailableError("Auth temporarily unavailable") from exc
        except jwt.PyJWKClientError as exc:
            raise AuthError("Signing key could not be resolved") from exc
        key = signing_key.key
    elif alg == "HS256" and settings.supabase_jwt_secret:
        key = settings.supabase_jwt_secret
    else:
        raise AuthError(f"Unsupported token algorithm: {alg}")

    try:
        claims = jwt.decode(
            token,
            key,
            algorithms=[alg],
            audience=settings.supabase_jwt_audience,
            issuer=settings.issuer,
            options={"require": ["exp", "sub", "aud", "iss"]},
            leeway=30,
        )
    except jwt.InvalidTokenError as exc:
        raise AuthError("Token validation failed") from exc

    return claims

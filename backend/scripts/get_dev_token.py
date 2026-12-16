"""Developer helper to fetch a Supabase JWT for Swagger/curl testing.

Run from backend/:
    python scripts/get_dev_token.py
"""

from getpass import getpass
from pathlib import Path
import sys
import httpx

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.core.config import get_settings


def main() -> int:
    settings = get_settings()
    supabase_url = settings.supabase_url.strip().rstrip("/")
    publishable_key = settings.supabase_publishable_key.strip()

    if not supabase_url or not publishable_key:
        print(
            "Error: SUPABASE_URL and SUPABASE_PUBLISHABLE_KEY must be set in backend/.env.",
            file=sys.stderr,
        )
        return 1

    email = input("Email: ").strip()
    if not email:
        print("Error: email is required.", file=sys.stderr)
        return 1

    password = getpass("Password: ")
    if not password:
        print("Error: password is required.", file=sys.stderr)
        return 1

    try:
        response = httpx.post(
            f"{supabase_url}/auth/v1/token?grant_type=password",
            headers={
                "apikey": publishable_key,
                "Content-Type": "application/json",
            },
            json={"email": email, "password": password},
            timeout=15.0,
        )
    except httpx.HTTPError as exc:
        print(f"Error connecting to Supabase Auth: {exc}", file=sys.stderr)
        return 1

    if response.status_code != 200:
        try:
            payload = response.json()
            message = payload.get("error_description") or payload.get("msg") or payload.get("message")
        except Exception:
            message = None
        print(
            f"Sign-in failed (HTTP {response.status_code}): {message or 'Check credentials'}",
            file=sys.stderr,
        )
        return 1

    access_token = response.json().get("access_token")
    if not access_token:
        print("Error: Supabase response did not include an access_token.", file=sys.stderr)
        return 1

    print(access_token)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

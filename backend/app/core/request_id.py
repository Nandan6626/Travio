import re
import uuid
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.core.logging import request_id_ctx

_SAFE_REQUEST_ID = re.compile(r"^[A-Za-z0-9-]{1,64}$")


def resolve_request_id(raw_value: str | None) -> str:
    """Return raw_value if safe (<=64 alphanumeric/hyphen chars), else a new uuid4 hex."""
    if raw_value and _SAFE_REQUEST_ID.match(raw_value):
        return raw_value
    return uuid.uuid4().hex


class RequestIdMiddleware:
    """ASGI middleware that assigns and propagates X-Request-ID on every request."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        incoming_id: str | None = None
        for name, value in scope.get("headers", []):
            if name.lower() == b"x-request-id":
                incoming_id = value.decode("latin-1")
                break

        request_id = resolve_request_id(incoming_id)
        scope.setdefault("state", {})["request_id"] = request_id
        token = request_id_ctx.set(request_id)

        async def send_with_request_id(message: Message) -> None:
            if message["type"] == "http.response.start":
                headers = list(message.get("headers", []))
                if not any(k.lower() == b"x-request-id" for k, _ in headers):
                    headers.append((b"x-request-id", request_id.encode("latin-1")))
                message = {**message, "headers": headers}
            await send(message)

        try:
            await self.app(scope, receive, send_with_request_id)
        finally:
            request_id_ctx.reset(token)

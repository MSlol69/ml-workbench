"""Bound JSON request bytes before FastAPI decodes untrusted inputs."""
from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from .limits import MAX_JSON_BYTES


class JsonBodyLimit:
    """Apply the local JSON budget without interfering with multipart streaming."""

    def __init__(self, app: ASGIApp) -> None:
        """Store the downstream FastAPI application."""
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        """Accumulate at most the configured budget and replay valid ASGI bodies."""
        if (
            scope["type"] != "http" or scope["method"] not in {"POST", "PATCH"}
            or not scope["path"].startswith("/api/")
            or (scope["method"] == "POST" and scope["path"].rstrip("/") == "/api/datasets")
        ):
            await self.app(scope, receive, send)
            return

        body = bytearray()
        while True:
            message = await receive()
            if message["type"] == "http.disconnect":
                return
            data = message.get("body", b"")
            if len(body) + len(data) > MAX_JSON_BYTES:
                response = JSONResponse(
                    {"detail": f"The JSON request exceeds the {MAX_JSON_BYTES:,} byte limit. Reduce the configuration."},
                    status_code=413,
                )
                await response(scope, receive, send)
                return
            body.extend(data)
            if not message.get("more_body"):
                break
        replayed = False

        async def replay() -> Message:
            """Send the bounded body once and forward later disconnect messages."""
            nonlocal replayed
            if replayed:
                return await receive()
            replayed = True
            return {"type": "http.request", "body": bytes(body), "more_body": False}

        await self.app(scope, replay, send)

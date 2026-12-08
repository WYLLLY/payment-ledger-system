"""A small JSON API must reject oversized bodies before parsing or running handlers."""

from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Message, Receive, Scope, Send

MAX_REQUEST_BYTES = 64 * 1024


class RequestBodyLimit:
    def __init__(self, app: ASGIApp, *, max_bytes: int = MAX_REQUEST_BYTES) -> None:
        self.app = app
        self.max_bytes = max_bytes

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        async def reject() -> None:
            await JSONResponse(
                {"detail": "Payload too large"},
                status_code=413,
                headers={"Cache-Control": "no-store"},
            )(scope, receive, send)

        for name, value in scope["headers"]:
            if name.lower() == b"content-length" and value.isdigit():
                # Lexical comparison avoids parsing arbitrarily large integer strings.
                length = value.lstrip(b"0") or b"0"
                limit = str(self.max_bytes).encode("ascii")
                if (len(length), length) > (len(limit), limit):
                    await reject()
                    return

        body = bytearray()
        while True:
            message = await receive()
            if message["type"] == "http.disconnect":
                return
            chunk = message.get("body", b"")
            if len(body) + len(chunk) > self.max_bytes:
                await reject()
                return
            body.extend(chunk)
            if not message.get("more_body", False):
                break

        replayed = False

        async def replay() -> Message:
            nonlocal replayed
            if replayed:
                return await receive()
            replayed = True
            return {"type": "http.request", "body": bytes(body), "more_body": False}

        await self.app(scope, replay, send)

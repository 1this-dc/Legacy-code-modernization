"""Bearer-token authentication for the MCP streamable HTTP transport.

The HTTP transport serves tools that write into the workspace root, so it is
guarded even on loopback: any local process — or a browser page tricked into a
same-host request — would otherwise reach the writer tools. stdio needs no
token, because the client already spawns the process with the operator's own
privileges.

The guard is a raw ASGI wrapper rather than ``BaseHTTPMiddleware`` so streamed
MCP responses are passed through without being buffered or re-chunked.
"""

from __future__ import annotations

import hmac
import json
from collections.abc import Awaitable, Callable
from typing import Any

Message = dict[str, Any]
Scope = dict[str, Any]
Receive = Callable[[], Awaitable[Message]]
Send = Callable[[Message], Awaitable[None]]
ASGIApp = Callable[[Scope, Receive, Send], Awaitable[None]]

_REALM = b'Bearer realm="xray-mcp"'
_BODY = json.dumps({"detail": "authentication required"}).encode("utf-8")


class BearerAuthMiddleware:
    """Reject every request that does not carry the exact bearer token.

    The token is compared in constant time and is never logged, echoed in a
    response or interpolated into an error message.
    """

    def __init__(self, app: ASGIApp, token: str) -> None:
        if not token:
            raise ValueError("BearerAuthMiddleware requires a non-empty token")
        self.app = app
        self._token = token.encode("utf-8")

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope.get("type") == "lifespan":
            # The session manager still has to start.
            await self.app(scope, receive, send)
            return
        if scope.get("type") != "http":
            # No other scope type is authenticated here, so refuse it rather
            # than forward an unauthenticated channel to the tools.
            if scope.get("type") == "websocket":
                await send({"type": "websocket.close", "code": 1008})
            return
        if not self._authorised(scope.get("headers") or []):
            await self._deny(send)
            return
        await self.app(scope, receive, send)

    def _authorised(self, headers: list[tuple[bytes, bytes]]) -> bool:
        supplied = [value for name, value in headers if name.lower() == b"authorization"]
        # Ambiguous duplicates are treated as an attack, not resolved by order.
        if len(supplied) != 1:
            return False
        scheme, separator, credential = supplied[0].partition(b" ")
        if not separator or scheme.lower() != b"bearer":
            return False
        return hmac.compare_digest(credential, self._token)

    @staticmethod
    async def _deny(send: Send) -> None:
        await send(
            {
                "type": "http.response.start",
                "status": 401,
                "headers": [
                    (b"content-type", b"application/json"),
                    (b"content-length", str(len(_BODY)).encode("ascii")),
                    (b"cache-control", b"no-store"),
                    (b"www-authenticate", _REALM),
                    (b"x-content-type-options", b"nosniff"),
                ],
            }
        )
        await send({"type": "http.response.body", "body": _BODY})

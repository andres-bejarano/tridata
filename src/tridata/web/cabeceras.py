"""Unidad 154 (S2 of the audit): no other page may put the app inside a frame.

Every response, the 403 of `Origen` included, carries four headers: the browser must not frame it (clickjacking: a
page that shows the app in an invisible frame and makes the user press «Borrar»), must not guess types and must not
tell other sites where the user came from. Only `frame-ancestors` in the CSP: a CSP for scripts would break the inline
`<script>` of the pages. A header already set by a route is not replaced.
"""
from __future__ import annotations

from starlette.types import ASGIApp, Message, Receive, Scope, Send

CABECERAS = (
    (b"content-security-policy", b"frame-ancestors 'none'"),
    (b"x-frame-options", b"DENY"),
    (b"x-content-type-options", b"nosniff"),
    (b"referrer-policy", b"same-origin"),
)


class Cabeceras:
    """Pure ASGI middleware: adds `CABECERAS` to every HTTP response."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        async def con_cabeceras(message: Message) -> None:
            if message["type"] == "http.response.start":
                headers = list(message.get("headers", []))
                ya = {nombre.lower() for nombre, _ in headers}
                headers.extend((nombre, valor) for nombre, valor in CABECERAS if nombre not in ya)
                message = {**message, "headers": headers}
            await send(message)

        await self.app(scope, receive, con_cabeceras)

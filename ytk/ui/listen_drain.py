"""End idle MCP listen streams the moment the hub is told to stop.

On protocol 2026-07-28 each Claude session holds a `subscriptions/listen`
POST open for server events. The SDK serves it as plain ASGI with nothing
watching for shutdown, so a restart waited out uvicorn's graceful bound on
every one. Ending a listen is the protocol's own cancel (the client closes
the response stream) and clients re-listen; tool calls are left to finish.
"""

from __future__ import annotations

import asyncio
import json
from collections.abc import Awaitable, Callable, MutableMapping
from typing import Any, cast

Scope = MutableMapping[str, Any]
Message = MutableMapping[str, Any]
Receive = Callable[[], Awaitable[Message]]
Send = Callable[[Message], Awaitable[None]]
ASGIApp = Callable[[Scope, Receive, Send], Awaitable[None]]

_loop: asyncio.AbstractEventLoop | None = None
_stopping: asyncio.Event | None = None


def _is_listen(body: bytes) -> bool:
    try:
        msg: object = json.loads(body)
    except ValueError:
        return False
    return (
        isinstance(msg, dict)
        and cast(dict[str, object], msg).get("method") == "subscriptions/listen"
    )


def stop() -> None:
    """Called from uvicorn's signal handler, which can interrupt the loop
    mid-step: the wake-up is scheduled, never run here."""
    if _loop is not None and _stopping is not None:
        _loop.call_soon_threadsafe(_stopping.set)


class ListenDrain:
    """ASGI middleware: a listen POST to /mcp hears a disconnect on stop()."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        global _loop, _stopping
        if scope["type"] != "http" or scope["method"] != "POST" or scope["path"] != "/mcp":
            await self.app(scope, receive, send)
            return
        if _stopping is None:
            _loop, _stopping = asyncio.get_running_loop(), asyncio.Event()
        stopping = _stopping
        # The body decides; it is read once and replayed to the app as sent.
        replay: list[Message] = []
        chunks: list[bytes] = []
        while True:
            msg = await receive()
            replay.append(msg)
            if msg["type"] != "http.request":
                break
            chunks.append(msg.get("body", b""))
            if not msg.get("more_body"):
                break
        listen = _is_listen(b"".join(chunks))

        async def replayed() -> Message:
            if replay:
                return replay.pop(0)
            if not listen:
                return await receive()
            heard = asyncio.ensure_future(receive())
            stopped = asyncio.ensure_future(stopping.wait())
            await asyncio.wait([heard, stopped], return_when=asyncio.FIRST_COMPLETED)
            if heard.done():
                stopped.cancel()
                return heard.result()
            heard.cancel()
            return {"type": "http.disconnect"}

        await self.app(scope, replayed, send)

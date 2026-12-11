"""The hub ends idle MCP listen streams on stop and leaves everything else."""

from __future__ import annotations

import asyncio
import json
from typing import Any

import pytest

from ytk.ui import listen_drain


@pytest.fixture(autouse=True)
def fresh_state(monkeypatch):
    monkeypatch.setattr(listen_drain, "_loop", None)
    monkeypatch.setattr(listen_drain, "_stopping", None)


def _request(method: str, path: str = "/mcp", http: str = "POST") -> tuple[dict[str, Any], Any]:
    body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": method}).encode()
    sent = [
        {"type": "http.request", "body": body[:10], "more_body": True},
        {"type": "http.request", "body": body[10:], "more_body": False},
    ]
    client_gone = asyncio.Event()

    async def receive() -> dict[str, Any]:
        if sent:
            return sent.pop(0)
        await client_gone.wait()
        return {"type": "http.disconnect"}

    return {"type": "http", "method": http, "path": path}, receive


async def _app_that_waits_for_disconnect(heard: list[Any], scope, receive, send) -> None:
    body = b""
    while True:
        msg = await receive()
        body += msg.get("body", b"")
        if not msg.get("more_body"):
            break
    heard.append(json.loads(body)["method"])
    heard.append((await receive())["type"])


def test_a_listen_stream_hears_a_disconnect_when_the_hub_stops():
    async def run() -> list[Any]:
        heard: list[Any] = []
        app = listen_drain.ListenDrain(
            lambda s, r, se: _app_that_waits_for_disconnect(heard, s, r, se)
        )
        scope, receive = _request("subscriptions/listen")
        task = asyncio.create_task(app(scope, receive, None))
        await asyncio.sleep(0.05)
        assert not task.done()
        listen_drain.stop()
        await asyncio.wait_for(task, 1)
        return heard

    assert asyncio.run(run()) == ["subscriptions/listen", "http.disconnect"]


def test_a_tool_call_is_left_to_finish():
    async def run() -> bool:
        heard: list[Any] = []
        app = listen_drain.ListenDrain(
            lambda s, r, se: _app_that_waits_for_disconnect(heard, s, r, se)
        )
        scope, receive = _request("tools/call")
        task = asyncio.create_task(app(scope, receive, None))
        await asyncio.sleep(0.05)
        listen_drain.stop()
        await asyncio.sleep(0.1)
        assert heard == ["tools/call"]
        done = task.done()
        task.cancel()
        return done

    assert asyncio.run(run()) is False


@pytest.mark.parametrize(("path", "http"), [("/api/memo", "POST"), ("/mcp", "GET")])
def test_other_requests_pass_through_untouched(path, http):
    async def run() -> Any:
        seen: list[Any] = []

        async def app(scope, receive, send):
            seen.append(receive)

        _, receive = _request("subscriptions/listen", path, http)
        await listen_drain.ListenDrain(app)(
            {"type": "http", "method": http, "path": path}, receive, None
        )
        return seen[0] is receive

    assert asyncio.run(run()) is True


def test_stop_before_any_request_is_harmless():
    listen_drain.stop()


def test_the_hub_server_tells_the_drain_when_it_is_stopped(monkeypatch):
    import signal

    from sse_starlette.sse import AppStatus

    from ytk.cli import hub_server

    # handle_exit runs through sse-starlette's patch, which sets this for the
    # whole process; left set, every later SSE response in the run ends empty.
    monkeypatch.setattr(AppStatus, "should_exit", False)
    told: list[int] = []
    monkeypatch.setattr(listen_drain, "stop", lambda: told.append(1))
    server = hub_server("ytk.ui.server:app", "127.0.0.1", 0)
    # Requests other than listens still get the bound to finish in.
    assert server.config.timeout_graceful_shutdown == 3
    server.handle_exit(signal.SIGTERM, None)
    assert server.should_exit and told == [1]

"""How long the hub takes to stop while Claude sessions hold MCP streams open.

    uv run python scripts/hub_shutdown_bench.py [clients] [listen|get] [drain|plain] [hub|mcp]

Serves ytk's MCP app alone (no hub lifespan: no loop, no watchers) with the
hub's uvicorn settings on a spare port, opens the push stream each Claude
session keeps, sends SIGTERM and times the exit. The live hub is untouched.
`listen` is what Claude Code holds (protocol 2026-07-28: a long POST);
`get` is the 2025 revision's standing GET stream. `plain` serves without
ytk.ui.listen_drain, as the hub did before it. `hub` serves the hub's own app
(every route and middleware) with a startup that only runs the MCP session
manager: no ingest revival, no loop, no watchers. `mcp` serves the MCP app alone.
"""

from __future__ import annotations

import json
import os
import signal
import socket
import subprocess
import sys
import threading
import time

import httpx

PORT = 6979
# Loaded by import string inside uvicorn's serve(), as the hub's app is.
SERVE = f"""
import sys, types
from ytk.cli import hub_server

def build():
    from ytk.ui.listen_drain import ListenDrain
    if sys.argv[2] == "mcp":
        from ytk.mcp_server import app as mcp
        inner = mcp.streamable_http_app(session_idle_timeout=None)
        return ListenDrain(inner) if sys.argv[1] == "drain" else inner
    from contextlib import asynccontextmanager
    import ytk.ui.server as srv

    @asynccontextmanager
    async def mcp_only(app):
        async with srv._mcp_sessions.run():
            yield

    srv.app.router.lifespan_context = mcp_only
    if sys.argv[1] == "plain":
        srv.app.user_middleware = [m for m in srv.app.user_middleware if m.cls is not ListenDrain]
    return srv.app

mod = types.ModuleType("bench_app")
mod.__getattr__ = lambda name: build() if name == "app" else None
sys.modules["bench_app"] = mod
hub_server("bench_app:app", "127.0.0.1", {PORT}).run()
"""
MODERN = "2026-07-28"
HEADERS = {"Accept": "application/json, text/event-stream", "Content-Type": "application/json"}


def wait_port(timeout: float = 30) -> None:
    end = time.time() + timeout
    while time.time() < end:
        with socket.socket() as s:
            if s.connect_ex(("127.0.0.1", PORT)) == 0:
                return
        time.sleep(0.05)
    sys.exit("the server never opened its port")


def session(client: httpx.Client) -> str:
    init = {
        "jsonrpc": "2.0",
        "id": 1,
        "method": "initialize",
        "params": {
            "protocolVersion": "2025-06-18",
            "capabilities": {},
            "clientInfo": {"name": "shutdown-bench", "version": "0"},
        },
    }
    r = client.post(f"http://127.0.0.1:{PORT}/mcp", json=init, headers=HEADERS)
    sid = r.headers["mcp-session-id"]
    note = {"jsonrpc": "2.0", "method": "notifications/initialized"}
    client.post(
        f"http://127.0.0.1:{PORT}/mcp", json=note, headers=HEADERS | {"mcp-session-id": sid}
    )
    return sid


def hold_stream(sid: str, opened: threading.Event, ended: dict[str, float]) -> None:
    with (
        httpx.Client(timeout=None) as c,
        c.stream(
            "GET",
            f"http://127.0.0.1:{PORT}/mcp",
            headers={"Accept": "text/event-stream", "mcp-session-id": sid},
        ) as r,
    ):
        opened.set()
        try:
            for _ in r.iter_bytes():
                pass
        except httpx.HTTPError:
            pass
    ended[sid] = time.time()


def hold_listen(n: int, opened: threading.Event, ended: dict[str, float]) -> None:
    meta = {
        "io.modelcontextprotocol/protocolVersion": MODERN,
        "io.modelcontextprotocol/clientInfo": {"name": "shutdown-bench", "version": "0"},
        "io.modelcontextprotocol/clientCapabilities": {},
    }
    body = {
        "jsonrpc": "2.0",
        "id": n,
        "method": "subscriptions/listen",
        "params": {"notifications": {"toolsListChanged": True}, "_meta": meta},
    }
    headers = HEADERS | {"MCP-Protocol-Version": MODERN, "Mcp-Method": "subscriptions/listen"}
    with (
        httpx.Client(timeout=None) as c,
        c.stream("POST", f"http://127.0.0.1:{PORT}/mcp", json=body, headers=headers) as r,
    ):
        try:
            for chunk in r.iter_bytes():
                if b"acknowledged" in chunk:
                    opened.set()
        except httpx.HTTPError:
            pass
    opened.set()
    ended[str(n)] = time.time()


def main(clients: int, kind: str, drain: str, app: str) -> None:
    server = subprocess.Popen(
        [sys.executable, "-c", SERVE, drain, app], stderr=subprocess.PIPE, text=True
    )
    try:
        wait_port()
        ended: dict[str, float] = {}
        for n in range(clients):
            opened = threading.Event()
            if kind == "get":
                with httpx.Client(timeout=10) as c:
                    args: tuple[object, ...] = (session(c), opened, ended)
                threading.Thread(target=hold_stream, args=args, daemon=True).start()
            else:
                threading.Thread(
                    target=hold_listen, args=(n + 1, opened, ended), daemon=True
                ).start()
            if not opened.wait(10):
                sys.exit(f"{kind} stream {n + 1} never opened")
        if ended:
            sys.exit(f"streams ended before the stop signal: {sorted(ended)}")
        time.sleep(1.0)
        t0 = time.time()
        os.kill(server.pid, signal.SIGTERM)
        server.wait(30)
        exit_s = time.time() - t0
    finally:
        if server.poll() is None:
            server.kill()
    err = server.stderr.read() if server.stderr else ""
    cancelled = "timeout graceful shutdown exceeded" in err
    streams = sorted(round(t - t0, 2) for t in ended.values())
    print(
        json.dumps(
            {
                "clients": clients,
                "kind": kind,
                "drain": drain,
                "app": app,
                "exit_s": round(exit_s, 2),
                "streams_ended_s": streams,
                "waited_out": cancelled,
            }
        )
    )


if __name__ == "__main__":
    args = sys.argv[1:] + [""] * 4
    main(int(args[0] or 3), args[1] or "listen", args[2] or "drain", args[3] or "hub")

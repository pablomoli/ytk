"""The MCP tools served from the hub process (#224)."""

import json

from fastapi.testclient import TestClient

HEADERS = {"accept": "application/json, text/event-stream", "host": "127.0.0.1:6969"}


def _rpc(client, body, session=None):
    headers = dict(HEADERS)
    if session:
        headers["mcp-session-id"] = session
    resp = client.post("/mcp", json=body, headers=headers)
    assert resp.status_code in (200, 202), resp.text
    return resp


def _result(resp):
    if resp.headers["content-type"].startswith("application/json"):
        return resp.json()
    data = [ln[5:] for ln in resp.text.splitlines() if ln.startswith("data:")]
    return json.loads(data[-1])


def test_hub_serves_the_tools_and_logs_the_calling_session(tmp_path, monkeypatch):
    from ytk import vault
    from ytk.ui import hub, server

    for name in (
        "resume_ingest",
        "probe_capture_health",
        "start_imessage_watcher",
        "warm_search",
        "start_loop",
        "stop_loop",
    ):
        monkeypatch.setattr(hub, name, lambda: None)
    log = tmp_path / "vault_read.jsonl"
    monkeypatch.setenv("YTK_READ_LOG", str(log))
    monkeypatch.setattr(vault, "read_note", lambda path: f"body of {path}")

    with TestClient(server.app) as client:
        init = _rpc(
            client,
            {
                "jsonrpc": "2.0",
                "id": 1,
                "method": "initialize",
                "params": {
                    "protocolVersion": "2025-06-18",
                    "capabilities": {},
                    "clientInfo": {"name": "test", "version": "0"},
                },
            },
        )
        session = init.headers["mcp-session-id"]
        _rpc(client, {"jsonrpc": "2.0", "method": "notifications/initialized"}, session)

        listed = _result(_rpc(client, {"jsonrpc": "2.0", "id": 2, "method": "tools/list"}, session))
        names = {t["name"] for t in listed["result"]["tools"]}
        assert {"vault_search", "vault_read", "fetch_url", "ask_answer", "work_next"} <= names
        read = next(t for t in listed["result"]["tools"] if t["name"] == "vault_read")
        assert set(read["inputSchema"]["properties"]) == {"path"}

        called = _result(
            _rpc(
                client,
                {
                    "jsonrpc": "2.0",
                    "id": 3,
                    "method": "tools/call",
                    "params": {"name": "vault_read", "arguments": {"path": "wiki/hot.md"}},
                },
                session,
            )
        )
        assert "body of wiki/hot.md" in json.dumps(called["result"])

    (row,) = [json.loads(ln) for ln in log.read_text().splitlines()]
    assert row["session"] == session[:12]


def test_mcp_route_is_matched_before_the_page_fallback():
    from ytk.ui import server

    paths = [getattr(r, "path", "") for r in server.app.router.routes]
    assert paths.index("/mcp") < paths.index("/{path:path}")


def test_session_start_names_the_restart_command_when_the_hub_is_down():
    import importlib.util
    import socket
    from pathlib import Path

    spec = importlib.util.spec_from_file_location(
        "session_start_brief", Path(__file__).parent.parent / "scripts" / "session_start_brief.py"
    )
    brief = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(brief)

    with socket.socket() as listening:
        listening.bind(("127.0.0.1", 0))
        listening.listen()
        port = listening.getsockname()[1]
        assert brief.hub_notice("127.0.0.1", port) == ""
    assert "launchctl kickstart -k gui/501/com.ytk.hub" in brief.hub_notice("127.0.0.1", port)


def test_a_failing_tool_tells_the_caller_why(monkeypatch, caplog):
    import asyncio

    import pytest
    from mcp.server.mcpserver.exceptions import ToolError

    from ytk import mcp_server, vault

    def stalled(path):
        raise OSError(11, "Resource deadlock avoided")

    monkeypatch.setenv("YTK_READ_LOG", "off")
    monkeypatch.setattr(vault, "read_note", stalled)
    with pytest.raises(ToolError, match="Resource deadlock avoided"):
        asyncio.run(mcp_server.app.call_tool("vault_read", {"path": "wiki/index.md"}))
    # The caller's one line cannot say where; the log must.
    failure = next(r for r in caplog.records if r.name == "ytk.mcp")
    assert "vault_read" in failure.getMessage()
    assert failure.exc_info is not None

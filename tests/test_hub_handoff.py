"""A restart hands the listening socket to new code instead of closing it."""

import os
import signal
import socket
import sys
from unittest.mock import MagicMock

import pytest
from click.testing import CliRunner

from ytk import hublock
from ytk.cli import HUB_FDS_ENV, _listen_sockets, cli, hub_server, serve_hub


def test_the_lock_names_the_hub_and_a_refused_second_instance_keeps_it(tmp_path):
    path = tmp_path / "hub.lock"
    first = hublock.acquire(path)
    assert first is not None
    hublock.record(first)
    assert hublock.acquire(path) is None
    held = hublock.holder(path)
    assert held is not None and held[0] == os.getpid()
    first.close()


def test_a_dead_or_foreign_pid_is_not_a_hub(tmp_path, monkeypatch):
    path = tmp_path / "hub.lock"
    path.write_text("999999 1.0\n")
    assert hublock.holder(path) is None
    path.write_text("")
    assert hublock.holder(path) is None
    path.write_text(f"{os.getpid()} 1.0\n")
    monkeypatch.setattr(hublock.subprocess, "run", lambda *a, **k: MagicMock(stdout="/usr/bin/vim"))
    assert hublock.holder(path) is None


def test_sighup_asks_for_a_handoff_without_a_signal_left_to_kill_the_process(monkeypatch):
    from ytk.ui import listen_drain

    told: list[int] = []
    monkeypatch.setattr(listen_drain, "stop", lambda: told.append(1))
    server = hub_server("ytk.ui.server:app", "127.0.0.1", 0)
    with server.capture_signals():
        assert signal.getsignal(signal.SIGHUP) == server.handle_handoff
        server.handle_handoff(signal.SIGHUP, None)
    assert server.handoff and server.should_exit and told == [1]
    assert server._captured_signals == []
    assert signal.getsignal(signal.SIGHUP) != server.handle_handoff


def test_a_handoff_execs_the_same_command_with_the_port_still_listening(monkeypatch):
    server = hub_server("ytk.ui.server:app", "127.0.0.1", 0)
    server.config.port = 0
    seen: dict = {}

    def run(sockets):
        for s in sockets:  # what uvicorn's startup does
            s.listen()
        seen["port"] = sockets[0].getsockname()[1]
        for s in sockets:  # what uvicorn's shutdown does
            s.close()
        server.handoff = True

    def execv(path, argv):
        seen["exec"] = (path, argv)
        seen["fds"] = os.environ[HUB_FDS_ENV]

    monkeypatch.setattr(server, "run", run)
    monkeypatch.setattr(os, "execv", execv)
    monkeypatch.delenv(HUB_FDS_ENV, raising=False)
    serve_hub(server)
    assert seen["exec"] == (sys.executable, sys.orig_argv)
    (fd,) = map(int, seen["fds"].split(","))
    assert os.get_inheritable(fd)
    passed = socket.socket(fileno=fd)
    assert passed.getsockname()[1] == seen["port"]
    with socket.create_connection(("127.0.0.1", seen["port"]), timeout=2):
        pass  # queued by the kernel: nobody accepts, nobody refuses
    passed.close()
    os.environ.pop(HUB_FDS_ENV)  # serve_hub set it outside monkeypatch


def test_a_plain_stop_does_not_exec(monkeypatch):
    server = hub_server("ytk.ui.server:app", "127.0.0.1", 0)
    monkeypatch.setattr(server, "run", lambda sockets: [s.close() for s in sockets])
    monkeypatch.setattr(os, "execv", lambda *a: pytest.fail("exec without a handoff"))
    serve_hub(server)


def test_the_new_code_serves_the_passed_socket_and_rebinds_if_the_port_changed(monkeypatch):
    listener = socket.create_server(("127.0.0.1", 0))
    port = listener.getsockname()[1]
    fd = os.dup(listener.fileno())
    listener.close()
    monkeypatch.setenv(HUB_FDS_ENV, str(fd))
    server = hub_server("ytk.ui.server:app", "127.0.0.1", port)
    (sock,) = _listen_sockets(server.config)
    assert sock.fileno() == fd and HUB_FDS_ENV not in os.environ
    sock.close()

    other = socket.create_server(("127.0.0.1", 0))
    monkeypatch.setenv(HUB_FDS_ENV, str(os.dup(other.fileno())))
    other.close()
    server.config.port = 0
    (fresh,) = _listen_sockets(server.config)
    assert fresh.fileno() != fd
    fresh.close()


def test_restart_hands_off_to_a_recorded_hub(monkeypatch):
    from ytk import cli as cli_mod

    states = iter([(4242, 1.0), (4242, 1.0), (4242, 2.0)])
    monkeypatch.setattr(hublock, "holder", lambda path=None: next(states))
    sent: list = []
    monkeypatch.setattr(cli_mod.os, "kill", lambda pid, sig: sent.append((pid, sig)))
    monkeypatch.setattr("urllib.request.urlopen", lambda *a, **k: None)
    monkeypatch.setattr(cli_mod.time, "sleep", lambda s: None)
    kick = MagicMock()
    monkeypatch.setattr(cli_mod.subprocess, "run", kick)
    result = CliRunner().invoke(cli, ["ui", "restart"])
    assert result.exit_code == 0, result.output
    assert sent == [(4242, signal.SIGHUP)] and "handed off" in result.output
    kick.assert_not_called()


def test_restart_without_a_recorded_hub_goes_through_launchd(monkeypatch):
    from ytk import cli as cli_mod

    monkeypatch.setattr(hublock, "holder", lambda path=None: None)
    kick = MagicMock(return_value=MagicMock(returncode=0, stderr=""))
    monkeypatch.setattr(cli_mod.subprocess, "run", kick)
    result = CliRunner().invoke(cli, ["ui", "restart"])
    assert result.exit_code == 0, result.output
    assert kick.call_args.args[0][:3] == ["launchctl", "kickstart", "-k"]


def test_a_stale_descriptor_falls_back_to_a_fresh_bind(monkeypatch):
    monkeypatch.setenv(HUB_FDS_ENV, "987")
    server = hub_server("ytk.ui.server:app", "127.0.0.1", 0)
    (sock,) = _listen_sockets(server.config)
    assert sock.fileno() != 987
    sock.close()

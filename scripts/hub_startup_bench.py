"""Where the hub's startup time goes, step by step, on a spare port.

    uv run python scripts/hub_startup_bench.py [runs]

Runs the real `ytk ui` path (CLI, hub lock, Chroma check, imports, the
startup hook, MCP session manager) on 127.0.0.1:6979 with the lock, ledger
and loop files in a temp dir. Four startup steps are stood in for, because
for real they touch live state or load a model: resume_ingest (revives real
ingests), start_imessage_watcher (writes ~/.ytk/reels_state.json),
probe_capture_health (journals a false alarm without the app's Full Disk
Access), and warm_search (loads the embedding model); its stand-in does only
the warm-up's imports, the part that competes with the first request. Each step's time is
printed; the parent times the port opening and the first answer.
"""

from __future__ import annotations

import json
import os
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request

PORT = 6979
CHILD = """
import json, os, sys, threading, time
T0 = float(sys.argv[1])
marks = {}
def mark(name):
    marks[name] = round(time.time() - T0, 3)
    print("MARK " + json.dumps({name: marks[name]}), flush=True)
mark("python started")
from ytk.ui import hub
mark("ytk.ui.hub imported")

def timed(name, fn):
    def run(*a, **k):
        t = time.time()
        try:
            return fn(*a, **k)
        finally:
            print("STEP " + json.dumps({name: round(time.time() - t, 3)}), flush=True)
    return run

def warm_imports():
    def run():
        t = time.time()
        import ytk.store, ytk.visual  # noqa: F401
        print("STEP " + json.dumps({"warm_search stand-in imports (thread)": round(time.time() - t, 3)}), flush=True)
    threading.Thread(target=run, daemon=True).start()

hub.resume_ingest = timed("resume_ingest (stub)", lambda: 0)
hub.start_imessage_watcher = timed("start_imessage_watcher (stub)", lambda *a, **k: True)
hub.warm_search = timed("warm_search (stand-in)", warm_imports)
hub.probe_capture_health = timed("probe_capture_health (stub)", lambda: [])
hub.start_loop = timed("start_loop", hub.start_loop)
from ytk.ui import words
words.warm = timed("words.warm", words.warm)
from ytk import chroma_runtime
chroma_runtime.wait_for_chroma = timed("wait_for_chroma", chroma_runtime.wait_for_chroma)
import ytk.cli as cli
mark("ytk.cli imported")
real_hub_server = cli.hub_server
def hub_server(*a, **k):
    mark("serving starts (uvicorn loads ytk.ui.server)")
    return real_hub_server(*a, **k)
cli.hub_server = hub_server
cli.cli(["ui", "--host", "127.0.0.1", "--port", "__PORT__"], standalone_mode=False)
""".replace("__PORT__", str(PORT))


def port_open() -> bool:
    with socket.socket() as s:
        return s.connect_ex(("127.0.0.1", PORT)) == 0


def one_run() -> dict[str, float]:
    if port_open():
        sys.exit(f"port {PORT} is already in use")
    tmp = tempfile.mkdtemp(prefix="hub-startup-")
    env = os.environ | {
        "YTK_HUB_LOCK": f"{tmp}/hub.lock",
        "YTK_LEDGER": f"{tmp}/ledger.db",
        "YTK_LOOP_HEALTH": f"{tmp}/loop-health.json",
        "YTK_LOOP_KILL": f"{tmp}/loop.kill",
        "YTK_LOOP_INERT": f"{tmp}/loop.inert",
        "YTK_CAPTURE_LOG": "off",
    }
    t0 = time.time()
    proc = subprocess.Popen(
        [sys.executable, "-c", CHILD, str(t0)],
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
    )
    out: dict[str, float] = {}
    try:
        while not port_open():
            if proc.poll() is not None or time.time() - t0 > 60:
                sys.exit(
                    "the hub never opened its port:\n" + (proc.stdout.read() if proc.stdout else "")
                )
            time.sleep(0.01)
        out["port open"] = round(time.time() - t0, 3)
        urllib.request.urlopen(f"http://127.0.0.1:{PORT}/api/ingest/status", timeout=30).read()
        out["first answer"] = round(time.time() - t0, 3)
        time.sleep(3)  # lets the background warm-ups report
    finally:
        proc.terminate()
        try:
            proc.wait(10)
        except subprocess.TimeoutExpired:
            proc.kill()
    for line in (proc.stdout.read() if proc.stdout else "").splitlines():
        if line.startswith(("MARK ", "STEP ")):
            out |= {(line[:4].lower() + ": " + k): v for k, v in json.loads(line[5:]).items()}
    return out


if __name__ == "__main__":
    for _ in range(int(sys.argv[1]) if len(sys.argv) > 1 else 3):
        print(json.dumps(one_run()))

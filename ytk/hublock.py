"""Single-instance guard for the hub (#38).

An exclusive flock on ~/.ytk/hub.lock, taken before uvicorn binds; the second
instance sees the lock and exits without ever reaching the port. The returned
file object must stay open for the life of the process — closing it releases
the lock. A served hub writes its pid and start time into the file, so
`ytk ui restart` can ask it to hand its socket to new code (SIGHUP).
"""

from __future__ import annotations

import fcntl
import os
import subprocess
import time
from pathlib import Path
from typing import IO


def lock_path() -> Path:
    """YTK_HUB_LOCK overrides so tests never contend with the live hub."""
    env = os.environ.get("YTK_HUB_LOCK")
    return Path(env) if env else Path.home() / ".ytk" / "hub.lock"


def acquire(path: Path | None = None) -> IO[str] | None:
    """Take the exclusive lock; None when another instance already holds it."""
    path = path or lock_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    # Append mode: a refused second instance must not truncate the holder's pid.
    handle = open(path, "a+")
    try:
        fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        handle.close()
        return None
    return handle


def record(handle: IO[str]) -> None:
    """Mark the held lock with this process's pid and start time."""
    handle.seek(0)
    handle.truncate()
    handle.write(f"{os.getpid()} {time.time():.3f}\n")
    handle.flush()


def holder(path: Path | None = None) -> tuple[int, float] | None:
    """The served hub's (pid, start time), or None when no live hub recorded one."""
    try:
        pid_s, started_s = (path or lock_path()).read_text().split()
        pid, started = int(pid_s), float(started_s)
        os.kill(pid, 0)
    except (OSError, ValueError):
        return None
    # A recycled pid would be some other program; only a ytk process is a hub.
    cmd = subprocess.run(["ps", "-p", str(pid), "-o", "command="], capture_output=True, text=True)
    return (pid, started) if "ytk" in cmd.stdout else None

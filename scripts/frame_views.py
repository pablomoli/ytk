"""Image views of every saved post, Mac side: ship frames and slides to a GPU box, bring vectors back.

    uv run python scripts/frame_views.py push <ssh-host> <ssh-port>
    uv run python scripts/frame_views.py pull <ssh-host> <ssh-port>

On the box: bash frame_views_setup.sh && . env.sh && python frame_views_gpu.py.
Vectors land beside each post as ~/.ytk/content/<key>/views/<model>.npz. The Hugging
Face token goes over ssh into the box's cache, never into the pod's settings.
"""

from __future__ import annotations

import argparse
import subprocess
from pathlib import Path

CONTENT = Path.home() / ".ytk" / "content"
REMOTE = "/workspace/content"
TOKEN = Path.home() / ".cache" / "huggingface" / "token"


def _ssh(host: str, port: str) -> list[str]:
    return ["ssh", "-p", port, "-o", "StrictHostKeyChecking=accept-new", f"root@{host}"]


def push(host: str, port: str) -> None:
    here = Path(__file__).parent
    ssh = " ".join(_ssh(host, port)[:-1])
    subprocess.run([*_ssh(host, port), f"mkdir -p {REMOTE}/items ~/.cache/huggingface"], check=True)
    with TOKEN.open("rb") as f:
        subprocess.run([*_ssh(host, port), "cat > ~/.cache/huggingface/token"], stdin=f, check=True)
    # exFAT drives grow macOS ._ sidecar files beside everything.
    subprocess.run(
        ["rsync", "-a", "-m", "--exclude=._*", "--include=*/", "--include=frames/f-*.jpg"]
        + [
            "--include=slide-*.webp",
            "--exclude=*",
            "-e",
            ssh,
            f"{CONTENT}/",
            f"root@{host}:{REMOTE}/items/",
        ],
        check=True,
    )
    subprocess.run(
        [
            "rsync",
            "-a",
            "-e",
            ssh,
            str(here / "frame_views_gpu.py"),
            str(here / "frame_views_setup.sh"),
        ]
        + [f"root@{host}:{REMOTE}/"],
        check=True,
    )
    print(f"pushed to {host}:{REMOTE}", flush=True)


def pull(host: str, port: str) -> None:
    ssh = " ".join(_ssh(host, port)[:-1])
    subprocess.run(
        ["rsync", "-a", "-m", "--include=*/", "--include=views/***", "--exclude=*", "-e", ssh]
        + [f"root@{host}:{REMOTE}/items/", f"{CONTENT}/"],
        check=True,
    )
    print(f"pulled views into {CONTENT}", flush=True)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0] if __doc__ else None)
    ap.add_argument("cmd", choices=["push", "pull"])
    ap.add_argument("host")
    ap.add_argument("port")
    a = ap.parse_args()
    (push if a.cmd == "push" else pull)(a.host, a.port)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

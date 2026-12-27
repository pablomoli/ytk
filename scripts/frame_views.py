"""Image views of every saved post, Mac side: ship frames and slides to a GPU box, bring vectors back.

    uv run python scripts/frame_views.py push <ssh-host> <ssh-port> [--new]
    uv run python scripts/frame_views.py pull <ssh-host> <ssh-port>

On the box: cd /workspace/fv && bash frame_views_setup.sh && . ./env.sh &&
python frame_views_gpu.py --root /workspace/content. The scripts get their own
folder: the setup's venv would otherwise land on the content pass's vLLM venv.
Vectors land beside each post as ~/.ytk/content/<key>/views/<model>.npz. The Hugging
Face token goes over ssh into the box's cache, never into the pod's settings.
"""

from __future__ import annotations

import argparse
import subprocess
from pathlib import Path

CONTENT = Path.home() / ".ytk" / "content"
REMOTE = "/workspace/content"
SCRIPTS = "/workspace/fv"
TOKEN = Path.home() / ".cache" / "huggingface" / "token"


def _ssh(host: str, port: str) -> list[str]:
    return ["ssh", "-p", port, "-o", "StrictHostKeyChecking=accept-new", f"root@{host}"]


MODELS = ("siglip2", "csd", "radio", "dinov3")


def push(host: str, port: str, new: bool = False) -> None:
    here = Path(__file__).parent
    ssh = " ".join(_ssh(host, port)[:-1])
    subprocess.run(
        [*_ssh(host, port), f"mkdir -p {REMOTE}/items {SCRIPTS} ~/.cache/huggingface"], check=True
    )
    with TOKEN.open("rb") as f:
        subprocess.run([*_ssh(host, port), "cat > ~/.cache/huggingface/token"], stdin=f, check=True)
    src = [f"{CONTENT}/"]
    if new:
        src = [
            str(d)
            for d in sorted(CONTENT.iterdir())
            if d.is_dir()
            and not all((d / "views" / f"{m}.npz").exists() for m in MODELS)
            and (any((d / "frames").glob("f-*.jpg")) or any(d.glob("slide-*.webp")))
        ]
        print(f"{len(src)} posts without views", flush=True)
        if not src:
            return
    # exFAT drives grow macOS ._ sidecar files beside everything.
    subprocess.run(
        ["rsync", "-a", "-m", "--exclude=._*", "--include=*/", "--include=frames/f-*.jpg"]
        + ["--include=slide-*.webp", "--exclude=*", "-e", ssh, *src]
        + [f"root@{host}:{REMOTE}/items/"],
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
        + [f"root@{host}:{SCRIPTS}/"],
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
    ap.add_argument("--new", action="store_true", help="push only posts missing a view")
    a = ap.parse_args()
    if a.cmd == "push":
        push(a.host, a.port, a.new)
    else:
        pull(a.host, a.port)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

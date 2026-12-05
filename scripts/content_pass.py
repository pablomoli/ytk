"""The content pass, Mac side: pick items, download them whole, ship to a GPU box, bring results back.

    uv run python scripts/content_pass.py pick [--tiktok 25] [--instagram 25] [--seed 0] [--extend]
    uv run python scripts/content_pass.py download [--source tiktok|instagram]
    uv run python scripts/content_pass.py push  <ssh-host> <ssh-port>
    uv run python scripts/content_pass.py pull  <ssh-host> <ssh-port>
    uv run python scripts/content_pass.py report

Items stage under ~/.ytk/content/<key>/ (key = the fetch layer's cache key):
video.*, read.json mirror, and after pull the GPU outputs. The download is the
item's read too, so it also saves read.json for the hub to fold. The GPU half
is scripts/content_gpu.py; it never sees cookies, only files.
"""

from __future__ import annotations

import argparse
import json
import random
import subprocess
import sys
import time
from pathlib import Path
from typing import Any, cast

from ytk import reads, reels
from ytk.fetch import cache_key, zen_profile
from ytk.ui import hub

CONTENT = Path.home() / ".ytk" / "content"
MANIFEST = CONTENT / "manifest.json"
REMOTE = "/workspace/content"
# Never below 1080p where the source has it: best video + best audio, merged.
FORMAT = "bv*+ba/b"


def _is_video_post(url: str) -> bool:
    kind = reels.classify_url(url)
    if kind == "tiktok":
        return "/video/" in url
    if kind == "instagram":
        return "/reel/" in url or "/reels/" in url
    return False


def pick(n_tiktok: int, n_instagram: int, seed: int, extend: bool) -> int:
    """Sample video posts; --extend appends that many more videos per source to the manifest."""
    rng = random.Random(seed)
    pool = [i for i in hub.queue_items() if _is_video_post(i.url)]
    chosen: list[dict[str, Any]] = _manifest() if extend and MANIFEST.exists() else []
    taken = {c["url"] for c in chosen}
    for kind, n in (("tiktok", n_tiktok), ("instagram", n_instagram)):
        urls = [i.url for i in pool if reels.classify_url(i.url) == kind and i.url not in taken]
        for url in rng.sample(urls, min(n, len(urls))):
            chosen.append({"url": url, "source": kind, "key": cache_key(url)})
    CONTENT.mkdir(parents=True, exist_ok=True)
    MANIFEST.write_text(json.dumps(chosen, indent=1))
    print(f"manifest holds {len(chosen)} items: {MANIFEST}", flush=True)
    return 0


def _manifest() -> list[dict[str, Any]]:
    return cast(list[dict[str, Any]], json.loads(MANIFEST.read_text()))


def _has_video_stream(path: Path) -> bool:
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-select_streams", "v", "-show_entries", "stream=codec_name"]
        + ["-of", "csv=p=0", str(path)],
        capture_output=True,
        text=True,
    ).stdout
    return bool(out.strip())


def _download_one(item: dict[str, Any], opts: dict[str, Any]) -> dict[str, Any]:
    import yt_dlp

    d = CONTENT / item["key"]
    d.mkdir(parents=True, exist_ok=True)
    t0 = time.monotonic()
    with yt_dlp.YoutubeDL(
        cast(
            Any,
            {
                "quiet": True,
                "no_warnings": True,
                "noprogress": True,
                "format": FORMAT,
                "merge_output_format": "mp4",
                "outtmpl": str(d / "video.%(ext)s"),
            }
            | opts,
        )
    ) as ydl:
        info = cast(dict[str, Any], ydl.extract_info(item["url"], download=True))
    rec = reads.summarize(item["url"], info)
    reads.save_read(item["url"], rec)
    (d / "read.json").write_text(json.dumps(rec, ensure_ascii=False, indent=1))
    video = next(iter(sorted(d.glob("video.*"))), None)
    photo = video is not None and not _has_video_stream(video)
    if photo and video is not None:
        # TikTok photo posts download as their soundtrack alone; they need the slides path.
        video = video.rename(d / f"audio{video.suffix}")
    if rec["thumbnail"] and not hub.has_cover(item["url"]):
        hub.fetch_cover(item["url"], rec["thumbnail"])
    return {
        "seconds": round(time.monotonic() - t0, 1),
        "bytes": video.stat().st_size if video else 0,
        "height": info.get("height"),
        "vcodec": info.get("vcodec"),
        "photo": photo,
    }


def download(source: str | None) -> int:
    items = [i for i in _manifest() if source is None or i["source"] == source]
    profile = zen_profile()
    misses = 0
    for n, item in enumerate(items, 1):
        d = CONTENT / item["key"]
        if any(d.glob("video.*")) or any(d.glob("audio.*")):
            continue
        opts: dict[str, Any] = {}
        if item["source"] == "instagram":
            if profile is None:
                print("no Zen profile found", flush=True)
                return 1
            # Browser cookies, never an instagrapi login (the 2026-08-14 automation flag).
            opts["cookiesfrombrowser"] = ("firefox", str(profile), None, None)
        try:
            stats = _download_one(item, opts)
            (d / "download.json").write_text(json.dumps(stats))
            status = f"ok {stats['bytes'] / 1e6:.1f} MB {stats['height']}p {stats['seconds']} s"
            if stats["photo"]:
                status = "photo post, set aside"
            misses = 0
        except Exception as exc:
            status = f"error {type(exc).__name__}: {str(exc)[:120]}"
            misses += 1
        print(f"[{n}/{len(items)}] {status}  {item['url']}", flush=True)
        if item["source"] == "instagram":
            if misses >= 2:
                print("two misses in a row: stopping (Instagram rule)", flush=True)
                return 1
            time.sleep(random.uniform(12, 22))
        else:
            time.sleep(random.uniform(2, 5))
    return 0


def _ssh(host: str, port: str) -> list[str]:
    return ["ssh", "-p", port, "-o", "StrictHostKeyChecking=accept-new", f"root@{host}"]


def push(host: str, port: str) -> int:
    here = Path(__file__).parent
    ssh = " ".join(_ssh(host, port)[:-1])
    subprocess.run([*_ssh(host, port), f"mkdir -p {REMOTE}/items"], check=True)
    keys = [i["key"] for i in _manifest() if any((CONTENT / i["key"]).glob("video.*"))]
    srcs = [str(CONTENT / k) for k in keys]
    subprocess.run(
        ["rsync", "-a", "-e", ssh, *srcs, f"root@{host}:{REMOTE}/items/"],
        check=True,
    )
    subprocess.run(
        [
            "rsync",
            "-a",
            "-e",
            ssh,
            str(here / "content_gpu.py"),
            str(here / "content_gpu_setup.sh"),
            f"root@{host}:{REMOTE}/",
        ],
        check=True,
    )
    print(f"pushed {len(keys)} items to {host}:{REMOTE}", flush=True)
    return 0


def pull(host: str, port: str) -> int:
    ssh = " ".join(_ssh(host, port)[:-1])
    # Outputs only: the videos already live here, the AV1 copies come back for measuring.
    subprocess.run(
        [
            "rsync",
            "-a",
            "--exclude=video.*",
            "--exclude=frames/",
            "-e",
            ssh,
            f"root@{host}:{REMOTE}/items/",
            f"{CONTENT}/",
        ],
        check=True,
    )
    subprocess.run(
        ["rsync", "-a", "-e", ssh, f"root@{host}:{REMOTE}/summary.json", f"{CONTENT}/"],
        check=True,
    )
    print(f"pulled results into {CONTENT}", flush=True)
    return 0


def _json(path: Path) -> dict[str, Any]:
    return cast(dict[str, Any], json.loads(path.read_text())) if path.exists() else {}


def report() -> int:
    rows: list[tuple[str, int, int]] = []
    for item in _manifest():
        d = CONTENT / item["key"]
        av1 = d / "video.av1.mp4"
        served = int(_json(d / "download.json").get("bytes", 0))
        rows.append((item["source"], served, av1.stat().st_size if av1.exists() else 0))
    for kind in ("tiktok", "instagram"):
        sub = [r for r in rows if r[0] == kind and r[1]]
        if not sub:
            continue
        served_mb = sum(r[1] for r in sub) / len(sub) / 1e6
        av1s = [r[2] for r in sub if r[2]]
        av1_mb = sum(av1s) / len(av1s) / 1e6 if av1s else float("nan")
        print(f"{kind}: n={len(sub)} served {served_mb:.1f} MB/item, AV1 {av1_mb:.1f} MB/item")
    summary = CONTENT / "summary.json"
    if summary.exists():
        print(summary.read_text())
    return 0


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0] if __doc__ else None)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("pick")
    p.add_argument("--tiktok", type=int, default=25)
    p.add_argument("--instagram", type=int, default=25)
    p.add_argument("--seed", type=int, default=0)
    p.add_argument("--extend", action="store_true")
    p = sub.add_parser("download")
    p.add_argument("--source", choices=["tiktok", "instagram"])
    for name in ("push", "pull"):
        p = sub.add_parser(name)
        p.add_argument("host")
        p.add_argument("port")
    sub.add_parser("report")
    a = ap.parse_args(argv)
    if a.cmd == "pick":
        return pick(a.tiktok, a.instagram, a.seed, a.extend)
    if a.cmd == "download":
        return download(a.source)
    if a.cmd == "push":
        return push(a.host, a.port)
    if a.cmd == "pull":
        return pull(a.host, a.port)
    return report()


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

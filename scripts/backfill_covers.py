"""Backfill missing covers for pending queue items, and convert old JPEG covers to WebP.

Writes only into ~/.ytk/covers; never the queue state, which the live hub owns.
Resumable: items that already have a cover are skipped.

    uv run python scripts/backfill_covers.py --source tiktok [--limit N] [--workers 3]
    uv run python scripts/backfill_covers.py --fresh
    uv run python scripts/backfill_covers.py --convert-jpeg

--fresh downloads every cover whose signed link is still live: CDN image
fetches only, no account or page calls, so it is safe for Instagram.
"""

from __future__ import annotations

import argparse
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed

from ytk import reels
from ytk.fetch import video_meta
from ytk.ui import hub


def _missing(source: str) -> list[reels.ReelItem]:
    items = [i for i in hub.queue_items() if reels.classify_url(i.url) == source]
    return [i for i in reversed(items) if not hub.has_cover(i.url)]


def _one(item: reels.ReelItem) -> tuple[str, str]:
    try:
        thumb = video_meta(item.url).get("thumbnail")
    except Exception as exc:
        return item.url, f"meta {type(exc).__name__}"
    if not thumb:
        return item.url, "no thumbnail"
    return item.url, "ok" if hub.fetch_cover(item.url, thumb) else "download failed"


def backfill(source: str, limit: int | None, workers: int) -> int:
    todo = _missing(source)[:limit]
    print(f"{source}: {len(todo)} items without a cover", flush=True)
    counts: dict[str, int] = {}
    t0 = time.monotonic()
    # Few workers keep the page reads at a human-browsing rate.
    with ThreadPoolExecutor(max_workers=workers) as pool:
        futures = [pool.submit(_one, item) for item in todo]
        for n, fut in enumerate(as_completed(futures), 1):
            url, status = fut.result()
            counts[status] = counts.get(status, 0) + 1
            rate = n / max(time.monotonic() - t0, 1e-6)
            left = (len(todo) - n) / rate if rate else 0
            print(f"[{n}/{len(todo)}] {status:<16} {url}  ({left / 60:.0f} min left)", flush=True)
    print("done:", ", ".join(f"{k} {v}" for k, v in sorted(counts.items())), flush=True)
    return 0 if counts.get("ok", 0) or not todo else 1


def convert_jpeg() -> int:
    from PIL import Image

    jpgs = sorted(hub.COVERS_DIR.glob("*.jpg"))
    before = after = 0
    for n, jpg in enumerate(jpgs, 1):
        webp = jpg.with_suffix(".webp")
        tmp = jpg.with_suffix(".tmp")
        try:
            with Image.open(jpg) as im:
                im.convert("RGB").save(tmp, "WEBP", quality=hub.COVER_WEBP_QUALITY, method=6)
        except Exception as exc:
            tmp.unlink(missing_ok=True)
            print(f"skip {jpg.name}: {type(exc).__name__}", flush=True)
            continue
        before += jpg.stat().st_size
        after += tmp.stat().st_size
        tmp.replace(webp)
        jpg.unlink()
        if n % 200 == 0:
            print(f"[{n}/{len(jpgs)}] {before / 1e6:.0f} MB -> {after / 1e6:.0f} MB", flush=True)
    print(f"converted {len(jpgs)}: {before / 1e6:.0f} MB -> {after / 1e6:.0f} MB", flush=True)
    return 0


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description="Backfill missing pending-queue covers.")
    ap.add_argument("--source", choices=["tiktok"], default="tiktok")
    ap.add_argument("--limit", type=int, default=None)
    ap.add_argument("--workers", type=int, default=3)
    ap.add_argument("--convert-jpeg", action="store_true")
    ap.add_argument("--fresh", action="store_true")
    args = ap.parse_args(argv)
    if args.fresh:
        kept = hub.keep_fresh_covers(hub.queue_items(), limit=10**9)
        print(f"kept {kept} covers from live links", flush=True)
        return 0
    if args.convert_jpeg:
        return convert_jpeg()
    return backfill(args.source, args.limit, args.workers)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

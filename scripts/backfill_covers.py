"""Backfill pending queue items: one metadata read each, kept whole, plus the cover.

Each read is saved as read.json beside the item's fetch evidence (ytk.reads);
the hub folds caption and author into the queue on its next refresh. Writes
only reads and ~/.ytk/covers, never the queue state, which the live hub owns.
Resumable: TikToks with a cover and Instagram posts with a saved read are skipped.

    uv run python scripts/backfill_covers.py --source tiktok [--limit N] [--workers 3]
    uv run python scripts/backfill_covers.py --source instagram [--limit N] [--retry-errors]
    uv run python scripts/backfill_covers.py --fresh
    uv run python scripts/backfill_covers.py --convert-jpeg

--fresh downloads every cover whose signed link is still live: CDN image
fetches only, no account or page calls, so it is safe for Instagram.
"""

from __future__ import annotations

import argparse
import random
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed

from ytk import reads, reels
from ytk.fetch import video_meta, zen_profile
from ytk.ui import hub

_POST_PATHS = ("/p/", "/reel/", "/reels/", "/tv/")


def _missing(source: str) -> list[reels.ReelItem]:
    items = [i for i in hub.queue_items() if reels.classify_url(i.url) == source]
    if source == "instagram":
        # Profile links have no single cover; counting them as misses would trip the stop.
        items = [i for i in items if any(p in i.url for p in _POST_PATHS)]
    return [i for i in reversed(items) if not hub.has_cover(i.url)]


def _one(item: reels.ReelItem) -> tuple[str, str]:
    try:
        info = video_meta(item.url)
    except Exception as exc:
        reads.save_error(item.url, f"{type(exc).__name__}: {exc}"[:500])
        return item.url, f"meta {type(exc).__name__}"
    rec = reads.summarize(item.url, info)
    reads.save_read(item.url, rec)
    if not rec["thumbnail"]:
        return item.url, "no thumbnail"
    return item.url, "ok" if hub.fetch_cover(item.url, rec["thumbnail"]) else "download failed"


def _instagram_todo(retry_errors: bool) -> list[reels.ReelItem]:
    posts = [
        i
        for i in reversed(hub.queue_items())
        if reels.classify_url(i.url) == "instagram" and any(p in i.url for p in _POST_PATHS)
    ]

    def wanted(item: reels.ReelItem) -> bool:
        rec = reads.load_read(item.url)
        return rec is None or (retry_errors and bool(rec.get("error")))

    todo = [i for i in posts if wanted(i)]
    # Rows missing a caption or cover first; the rest only add date and duration.
    return sorted(todo, key=lambda i: bool(i.text) and hub.has_cover(i.url))


def backfill_instagram(limit: int | None, retry_errors: bool) -> int:
    profile = zen_profile()
    if profile is None:
        print("no Zen profile found", flush=True)
        return 1
    # Browser cookies, never an instagrapi login (the 2026-08-14 automation flag).
    opts = {
        "ignore_no_formats_error": True,
        "cookiesfrombrowser": ("firefox", str(profile), None, None),
    }
    todo = _instagram_todo(retry_errors)[:limit]
    print(f"instagram: {len(todo)} posts without a saved read, paced 12-22 s", flush=True)
    counts: dict[str, int] = {}
    misses = 0
    for n, item in enumerate(todo, 1):
        try:
            rec = reads.summarize(item.url, video_meta(item.url, opts))
            reads.save_read(item.url, rec)
            if hub.has_cover(item.url) or (
                rec["thumbnail"] and hub.fetch_cover(item.url, rec["thumbnail"])
            ):
                status = "ok"
            else:
                status = "read, no cover"
        except Exception as exc:
            reads.save_error(item.url, f"{type(exc).__name__}: {exc}"[:500])
            status = f"error {type(exc).__name__}"
            print(f"    {str(exc)[:160]}", flush=True)
        counts[status] = counts.get(status, 0) + 1
        misses = misses + 1 if status.startswith("error") else 0
        left = (len(todo) - n) * 17 / 60
        print(f"[{n}/{len(todo)}] {status:<16} {item.url}  ({left:.0f} min left)", flush=True)
        if misses >= 2:
            print("two misses in a row: stopping (Instagram rule)", flush=True)
            break
        # 12-22 s spacing: 476 reels at this pace raised no flag (2026-09-30).
        time.sleep(random.uniform(12, 22))
    print("done:", ", ".join(f"{k} {v}" for k, v in sorted(counts.items())), flush=True)
    return 0 if misses < 2 else 1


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
    ap.add_argument("--source", choices=["tiktok", "instagram"], default="tiktok")
    ap.add_argument("--limit", type=int, default=None)
    ap.add_argument("--workers", type=int, default=3)
    ap.add_argument("--convert-jpeg", action="store_true")
    ap.add_argument("--fresh", action="store_true")
    ap.add_argument("--retry-errors", action="store_true")
    args = ap.parse_args(argv)
    if args.fresh:
        kept = hub.keep_fresh_covers(hub.queue_items(), limit=10**9)
        print(f"kept {kept} covers from live links", flush=True)
        return 0
    if args.convert_jpeg:
        return convert_jpeg()
    if args.source == "instagram":
        return backfill_instagram(args.limit, args.retry_errors)
    return backfill(args.source, args.limit, args.workers)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

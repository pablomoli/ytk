"""Backfill captions onto Instagram queue rows discovered before caption capture.

Rows queued by DM-share discovery before that path read `caption_text` carry no
title and no text, so the inbox renders them `untitled`. This walks them
newest-first, fetches each caption through the authenticated instagrapi client,
and merges the result back into the live queue.

Selection is on missing content, not on `hydrated_at`: rows stamped by the old
refuse-to-fetch branch look hydrated but never were. The consequence is that a
post genuinely without a caption stays a candidate and is re-checked on a later
run; `--limit` bounds the cost when that matters.

The hub writes the same file from another process, so captured fields are
merged by url onto rows that still lack them rather than saved from a stale
snapshot, and a checkpoint lands every few rows so an interrupted sweep keeps
what it fetched.

MEASURED RISK, 2026-08-14: sweeping this at scale got the account flagged with
"We suspect automated behavior on your account". The run that did it was ~260
media_info calls across three process invocations (each a fresh login, since
the client cache is per-process) in a few hours. 4s pacing showed the first
soft-throttle at ~row 108; raising it to 8s did not help, which points at the
repeated logins and sustained volume rather than the gap between fetches.

Treat a full sweep as something to justify, not a routine repair. Small,
occasional, supervised batches only, and stop at the first HTML-instead-of-JSON
response rather than pacing around it.

Usage:
    uv run python scripts/backfill_ig_captions.py --dry-run
    uv run python scripts/backfill_ig_captions.py --limit 50 --pacing 8
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from ytk import hydrate, reels

CHECKPOINT_EVERY = 10


def needs_caption(item: reels.ReelItem) -> bool:
    """An Instagram row the inbox has nothing to render for."""
    return reels.classify_url(item.url) == "instagram" and not item.title and not item.text


def select(state: reels.ReelsState, limit: int = 0) -> list[reels.ReelItem]:
    """Candidates newest-first, per the repo's reverse-chronological sweep rule."""
    rows = [item for item in reversed(state.pending) if needs_caption(item)]
    return rows[:limit] if limit else rows


def merge_into_live(captured: dict[str, reels.ReelItem], path: Path) -> int:
    """Re-read the live queue and apply captured fields to rows still missing them."""
    if not captured:
        return 0
    state = reels.load_state(path)
    applied = 0
    for item in state.pending:
        src = captured.get(item.url)
        if src is None or not needs_caption(item):
            continue
        item.title = src.title
        item.text = src.text
        item.author = item.author or src.author
        if src.preview_url:
            item.preview_url = src.preview_url
        item.hydrated_at = src.hydrated_at
        item.hydrate_error = src.hydrate_error
        applied += 1
    reels.save_state(state, path)
    return applied


def main() -> None:
    # Loaded here, not at import: this module is imported by its tests, and an
    # import that pulls the developer's real .env into os.environ defeats the
    # hermetic-test guards in tests/conftest.py.
    from dotenv import load_dotenv

    # Same order as ytk/cli.py: the global install location holds the session
    # cookie, and a worktree has no project-local .env at all.
    load_dotenv(Path.home() / ".ytk" / ".env")
    load_dotenv()

    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--state", type=Path, default=reels.STATE_PATH)
    ap.add_argument(
        "--pacing",
        type=float,
        default=hydrate.INSTAGRAM_PACING_SECONDS,
        help="seconds between fetches; raise it when graphql starts returning HTML",
    )
    args = ap.parse_args()
    hydrate.INSTAGRAM_PACING_SECONDS = args.pacing

    state = reels.load_state(args.state)
    rows = select(state, args.limit)
    total = sum(1 for item in state.pending if needs_caption(item))
    print(f"{total} instagram rows without content; {len(rows)} selected")

    if args.dry_run:
        for item in rows[:20]:
            print("  ", item.url)
        return
    if not hydrate.instagram_auth_available():
        raise SystemExit(
            "INSTAGRAM_SESSIONID is not set. Copy the 'sessionid' cookie from an "
            "instagram.com browser session into .env (or ~/.ytk/.env)."
        )

    captured: dict[str, reels.ReelItem] = {}
    filled = empty = failed = 0
    for i, item in enumerate(rows, 1):
        try:
            hydrate.hydrate_item(item)
            captured[item.url] = item
            if item.hydrate_error:
                failed += 1
                print(f"[{i}/{len(rows)}] FAIL {item.url}: {item.hydrate_error}")
            elif item.title or item.text:
                filled += 1
                print(f"[{i}/{len(rows)}] {item.url} -> {item.title or item.text[:60]!r}")
            else:
                empty += 1
                print(f"[{i}/{len(rows)}] {item.url} -> no caption on the post")
        except KeyboardInterrupt:
            print("\ninterrupted; checkpointing what was fetched")
            break
        if i % CHECKPOINT_EVERY == 0:
            merge_into_live(captured, args.state)
            captured = {}

    merge_into_live(captured, args.state)
    print(f"done: {filled} filled, {empty} without a caption, {failed} failed")


if __name__ == "__main__":
    main()

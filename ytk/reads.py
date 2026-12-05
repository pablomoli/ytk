"""One metadata read per pending item, kept whole.

A page read returns caption, author, date, duration and cover together; each is
saved beside the item's fetch-layer evidence as read.json, so nothing asks the
platform twice for what one answer already held. The hub folds the saved
fields into the queue (fold_reads); scripts never write the queue state.
"""

from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any, cast

from . import reels
from .fetch import cache_key, fetch_dir

READ_FILE = "read.json"


def read_path(url: str) -> Path:
    return fetch_dir() / cache_key(url) / READ_FILE


def _handle(url: str, info: dict[str, Any]) -> str | None:
    # yt-dlp: Instagram's handle is `channel` (uploader is the display name,
    # uploader_id the numeric pk); TikTok's is `uploader`.
    key = "channel" if reels.classify_url(url) == "instagram" else "uploader"
    return cast(str | None, info.get(key))


def summarize(url: str, info: dict[str, Any]) -> dict[str, Any]:
    """The fields of a yt-dlp info dict worth keeping; the rest is signed links and noise."""
    entries = [e for e in cast(list[dict[str, Any]], info.get("entries") or []) if e]
    first = entries[0] if entries else {}
    thumb = info.get("thumbnail") or first.get("thumbnail")
    caption = info.get("description") or first.get("description")
    return {
        "url": url,
        "id": info.get("id"),
        "caption": (caption or "").strip() or None,
        "author": _handle(url, info) or _handle(url, first),
        "display_name": info.get("uploader") or first.get("uploader"),
        "upload_date": info.get("upload_date") or first.get("upload_date"),
        "timestamp": info.get("timestamp") or first.get("timestamp"),
        "duration": info.get("duration"),
        "width": info.get("width"),
        "height": info.get("height"),
        "slides": len(entries) if entries else (0 if info.get("formats") else 1),
        "like_count": info.get("like_count"),
        "comment_count": info.get("comment_count"),
        "thumbnail": thumb,
        "read_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
    }


def save_read(url: str, record: dict[str, Any]) -> Path:
    path = read_path(url)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(record, ensure_ascii=False, indent=1))
    tmp.replace(path)
    return path


def save_error(url: str, error: str) -> Path:
    return save_read(
        url, {"url": url, "error": error, "read_at": time.strftime("%Y-%m-%dT%H:%M:%S")}
    )


def load_read(url: str) -> dict[str, Any] | None:
    path = read_path(url)
    try:
        return cast(dict[str, Any], json.loads(path.read_text()))
    except (FileNotFoundError, json.JSONDecodeError):
        return None


def fold_reads(items: list[reels.ReelItem]) -> int:
    """Fill missing caption and author from saved reads; never overwrite. Returns items changed."""
    changed = 0
    for item in items:
        if item.text and item.author:
            continue
        rec = load_read(item.url)
        if not rec or rec.get("error"):
            continue
        before = (item.text, item.author)
        if not item.text and rec.get("caption"):
            item.text = rec["caption"]
        if not item.author and rec.get("author"):
            item.author = rec["author"]
        changed += (item.text, item.author) != before
    return changed

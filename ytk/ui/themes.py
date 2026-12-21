"""The /themes picker: pieces cut by scripts/content_themes.py --pieces, buckets authored by hand.

pieces.json is regenerated; buckets.yaml is the owner's and is only ever written from the page.
A bucket stores its post keys as well as its piece ids, so a later re-cut cannot lose a choice.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, cast

import yaml

CONTENT = Path.home() / ".ytk" / "content"
_KEY = re.compile(r"^[0-9a-f]{12}$")
_FILE = re.compile(r"^(video\.(mp4|webm|mov|mkv)|slide-\d{1,3}\.webp|f-\d{1,2}\.jpg)$")


def label(d: Path) -> str:
    """How the hub shows a post: its author and the start of its caption."""
    f = d / "read.json"
    r = cast(dict[str, Any], json.loads(f.read_text())) if f.exists() else {}
    cap = " ".join((r.get("caption") or "").split())[:70] or "(no caption)"
    return f"@{r.get('author') or '?'}: {cap}"


def post(d: Path) -> dict[str, Any]:
    """What a page needs to draw one post."""
    f = d / "read.json"
    r = cast(dict[str, Any], json.loads(f.read_text())) if f.exists() else {}
    url = str(r.get("url") or "")
    video = next((p.name for p in sorted(d.glob("video.*")) if p.suffix != ".json"), None)
    frames = len(list((d / "frames").glob("f-*.jpg"))) if (d / "frames").is_dir() else 0
    return {
        "label": label(d),
        "source": "instagram" if "instagram.com" in url else "tiktok",
        "url": url,
        "video": video,
        "slides": len(list(d.glob("slide-*.webp"))),
        "frames": frames,
    }


# pieces.json is cut by hand, rarely; posts pulled since then are added from their folders.
_cache: dict[str, tuple[tuple[int, int], dict[str, Any]]] = {}


def load(root: Path = CONTENT) -> dict[str, Any]:
    pieces = root / "pieces.json"
    if not pieces.exists():
        raise FileNotFoundError("run: uv run python scripts/content_themes.py --pieces 25")
    # A new post folder changes the content folder's mtime.
    stamp = (pieces.stat().st_mtime_ns, root.stat().st_mtime_ns)
    hit = _cache.get(str(root))
    if hit is None or hit[0] != stamp:
        data: dict[str, Any] = json.loads(pieces.read_text())
        posts = cast(dict[str, Any], data["posts"])
        for v in root.glob("*/vectors.npz"):
            if v.parent.name not in posts and _KEY.match(v.parent.name):
                posts[v.parent.name] = post(v.parent)
        hit = (stamp, data)
        _cache[str(root)] = hit
    return {**hit[1], "buckets": load_buckets(root)}


def load_buckets(root: Path = CONTENT) -> list[dict[str, Any]]:
    f = root / "buckets.yaml"
    if not f.exists():
        return []
    data = cast(dict[str, Any], yaml.safe_load(f.read_text()) or {})
    return cast(list[dict[str, Any]], data.get("buckets") or [])


def save_buckets(buckets: Any, root: Path = CONTENT) -> int:
    if not isinstance(buckets, list):
        raise ValueError("buckets must be a list")
    names: set[str] = set()
    clean: list[dict[str, Any]] = []
    for i, raw in enumerate(cast(list[Any], buckets)):
        if not isinstance(raw, dict):
            raise ValueError(f"bucket {i} needs a name")
        b = cast(dict[str, Any], raw)
        name = str(b.get("name") or "").strip()
        if not name:
            raise ValueError(f"bucket {i} needs a name")
        if name in names:
            raise ValueError(f"two buckets are named {name!r}")
        names.add(name)
        pieces = [str(p) for p in cast(list[Any], b.get("pieces") or [])]
        keys = [str(k) for k in cast(list[Any], b.get("keys") or []) if _KEY.match(str(k))]
        clean.append({"name": name, "pieces": pieces, "keys": keys})
    f = root / "buckets.yaml"
    tmp = f.with_suffix(".yaml.tmp")
    tmp.write_text(yaml.safe_dump({"version": 1, "buckets": clean}, sort_keys=False))
    tmp.replace(f)
    return len(clean)


def media_path(key: str, name: str, root: Path = CONTENT) -> Path | None:
    """A post's video, slide or frame; None for anything outside that whitelist."""
    if not _KEY.match(key) or not _FILE.match(name):
        return None
    base = root / key
    path = base / "frames" / name if name.startswith("f-") else base / name
    return path if path.is_file() else None

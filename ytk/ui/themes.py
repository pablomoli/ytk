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


def load(root: Path = CONTENT) -> dict[str, Any]:
    pieces = root / "pieces.json"
    if not pieces.exists():
        raise FileNotFoundError("run: uv run python scripts/content_themes.py --pieces 25")
    data: dict[str, Any] = json.loads(pieces.read_text())
    data["buckets"] = load_buckets(root)
    return data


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


def load_artsy(root: Path = CONTENT) -> dict[str, list[str]]:
    """The owner's artsy stack: posts flagged artsy, and posts shown on a page he moved past."""
    f = root / "artsy.yaml"
    data = cast(dict[str, Any], yaml.safe_load(f.read_text()) or {}) if f.exists() else {}
    return {k: [str(x) for x in cast(list[Any], data.get(k) or [])] for k in ("artsy", "seen")}


def save_artsy(data: Any, root: Path = CONTENT) -> dict[str, int]:
    if not isinstance(data, dict):
        raise ValueError("artsy needs artsy and seen lists")
    d = cast(dict[str, Any], data)
    clean: dict[str, list[str]] = {}
    for name in ("artsy", "seen"):
        raw = d.get(name)
        if not isinstance(raw, list):
            raise ValueError(f"{name} must be a list")
        clean[name] = list(
            dict.fromkeys(str(k) for k in cast(list[Any], raw) if _KEY.match(str(k)))
        )
    # A post flagged artsy is never also only seen.
    clean["seen"] = [k for k in clean["seen"] if k not in set(clean["artsy"])]
    f = root / "artsy.yaml"
    tmp = f.with_suffix(".yaml.tmp")
    tmp.write_text(yaml.safe_dump({"version": 1, **clean}, sort_keys=False))
    tmp.replace(f)
    return {k: len(v) for k, v in clean.items()}

"""What the orb reads beyond the map: tile vectors, the pending ring and a queue snapshot.

All of it is baked by scripts/orb_spike/bake.sh into ~/.ytk/orb-spike and only read here.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, cast

import numpy as np
from numpy.typing import NDArray

BAKE = Path.home() / ".ytk" / "orb-spike"
PAUSED = 7 * 24 * 60  # a pull cadence this long, in minutes, means the source is on hold

_loaded: dict[str, Any] = {}


def _vecs() -> NDArray[np.float32]:
    if "vecs" not in _loaded:
        _loaded["vecs"] = np.load(BAKE / "orb_vecs.npy")
    return cast(NDArray[np.float32], _loaded["vecs"])


def _nearest(words: str, n: int) -> list[dict[str, Any]]:
    """The tiles whose own vectors sit nearest the words; logs nothing."""
    from ytk.store import _embed_query  # pyright: ignore[reportPrivateUsage]

    v = np.asarray(_embed_query(words), dtype=np.float32)
    v /= np.linalg.norm(v) + 1e-12
    sim = _vecs() @ v
    return [{"i": int(i), "s": round(float(sim[i]), 4)} for i in np.argsort(-sim)[:n]]


def search(q: str, n: int = 12) -> dict[str, Any]:
    q = q.strip()
    return {"hits": _nearest(q, n) if q else []}


def pending(u: str, n: int = 6) -> dict[str, Any]:
    """One pending item's row from the queue snapshot, and the tiles its words sit nearest."""
    if "queue" not in _loaded:
        rows = json.loads((BAKE / "queue.json").read_text())["items"]
        _loaded["queue"] = {r["url"]: r for r in rows}
    r = cast(dict[str, dict[str, Any]], _loaded["queue"]).get(u)
    if r is None:
        return {"row": None, "hits": []}
    asked = "" if r.get("reflection_answered") else r.get("reflection_question") or ""
    row = {k: r.get(k) or "" for k in ("title", "text", "author", "source", "shared_at")}
    row["question"] = asked
    words = " ".join(x for x in (row["title"], row["text"]) if x).strip()[:1000]
    return {"row": row, "hits": _nearest(words, n) if words else []}


def queue() -> dict[str, Any]:
    """Which ring items have left the queue or are with the ingest job, and which sources are on hold."""
    from ytk.config import load_config
    from ytk.ui import hub

    if "ring" not in _loaded:
        _loaded["ring"] = [r["u"] for r in json.loads((BAKE / "ring.json").read_text())["items"]]
    ring = cast(list[str], _loaded["ring"])
    waiting = {i.url for i in hub.queue_items()}
    job = cast(dict[str, Any], hub.job_status())  # pyright: ignore[reportUnknownMemberType]
    held = {*cast(list[str], job["queued"]), cast(str, job["current"])}
    cadence = load_config().hub.cadence_minutes
    return {
        "sandbox": False,
        "paused": sorted(s for s, m in cadence.items() if m >= PAUSED),
        "gone": [k for k, u in enumerate(ring) if u not in waiting],
        "waiting": [k for k, u in enumerate(ring) if u in held],
    }

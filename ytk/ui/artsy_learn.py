"""The /artsy stack learns from the owner's flags and picks part of each page.

Flags are positives, posts he moved past ("seen") weak negatives. A small logistic
model per image space retrains on every step; the blend weighs each space by how well
it predicts his flags under cross-validation. A page mixes random posts with posts the
blend is least sure of and most sure he flags. Every score is logged when a post is
served, before its label exists, so the score on random posts that later get a label
is an honest out-of-sample test.
"""

from __future__ import annotations

import json
import random
import threading
import time
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, cast

import numpy as np
from numpy.typing import NDArray

from ytk.ui.themes import CONTENT

Floats = NDArray[np.float64]

SPACES = {"siglip2": "pooled", "dinov3": "cls", "radio": "summary", "csd": "style"}
NAMES = {"siglip2": "SigLIP 2", "dinov3": "DINOv3", "radio": "C-RADIOv4", "csd": "CSD"}
DIMS = 128
WARMUP = 30  # flags (and seen posts) before the model picks anything
MIX = (("random", 8), ("unsure", 4), ("sure", 2))  # share of a page, out of 14
MIN_EVAL = 20  # tested posts before a score is shown


@dataclass
class Views:
    keys: list[str]
    spaces: dict[str, Floats]

    def index(self) -> dict[str, int]:
        return {k: i for i, k in enumerate(self.keys)}


_lock = threading.Lock()
_views: Views | None = None
_building = False
_fit: dict[str, Any] = {"round": 0}  # the last retrain, shown on the page


def _unit(x: Floats) -> Floats:
    return x / np.linalg.norm(x, axis=-1, keepdims=True).clip(1e-9)


def build_views(root: Path = CONTENT) -> Views:
    """Each post's frames averaged per space, centered, cut to DIMS principal axes and standardized."""
    keys: list[str] = []
    rows: dict[str, list[Floats]] = {f: [] for f in SPACES}
    for d in sorted(root.glob("*/views")):
        if not all((d / f"{f}.npz").exists() for f in SPACES):
            continue
        keys.append(d.parent.name)
        for f, k in SPACES.items():
            frames = np.asarray(np.load(d / f"{f}.npz")[k], dtype=np.float64)
            rows[f].append(_unit(frames).mean(0))
    spaces: dict[str, Floats] = {}
    for f in SPACES:
        if len(keys) < 2:
            spaces[f] = np.zeros((len(keys), DIMS))
            continue
        x = _unit(np.stack(rows[f]))
        x = _unit(x - x.mean(0))
        svd = np.linalg.svd(x - x.mean(0), full_matrices=False)  # type: ignore[reportUnknownVariableType]
        u, s = cast(Floats, svd[0]), cast(Floats, svd[1])
        z: Floats = u[:, :DIMS] * s[:DIMS]
        spaces[f] = z / z.std(0).clip(1e-6)
    np.savez(root / "artsy_views.npz", keys=np.array(keys), **spaces)
    return Views(keys, spaces)


def _load(root: Path) -> Views | None:
    f = root / "artsy_views.npz"
    if not f.exists():
        return None
    z = np.load(f)
    return Views(
        [str(k) for k in z["keys"]],
        {s: np.asarray(z[s], dtype=np.float64) for s in SPACES},
    )


def views(root: Path = CONTENT, wait: bool = False) -> Views | None:
    """The cached vectors; the first call builds them in the background unless `wait`."""
    global _views, _building
    with _lock:
        if _views is not None:
            return _views
        _views = _load(root)
        if _views is not None or _building:
            return _views
        _building = True

    def build() -> None:
        global _views, _building
        try:
            v = build_views(root)
            with _lock:
                _views = v
        finally:
            _building = False

    if wait:
        build()
        return _views
    threading.Thread(target=build, daemon=True).start()
    return None


def reset() -> None:
    global _views, _building
    with _lock:
        _views, _building = None, False
        _fit.clear()
        _fit["round"] = 0


def scores(v: Views, artsy: list[str], seen: list[str]) -> dict[str, Floats] | None:
    """Every post's probability of a flag, per space and blended ("all"); None before WARMUP."""
    from sklearn.linear_model import LogisticRegression  # type: ignore[reportMissingTypeStubs]
    from sklearn.model_selection import (  # type: ignore[reportMissingTypeStubs]
        cross_val_score,  # type: ignore[reportUnknownVariableType]
    )

    index = v.index()
    pos = [index[k] for k in artsy if k in index]
    neg = [index[k] for k in seen if k in index]
    if len(pos) < WARMUP or len(neg) < WARMUP:
        return None
    rows = np.array(pos + neg)
    y = np.r_[np.ones(len(pos)), np.zeros(len(neg))]
    out: dict[str, Floats] = {}
    weights: dict[str, float] = {}
    for f in SPACES:
        x = v.spaces[f]
        m = LogisticRegression(C=0.1, class_weight="balanced", max_iter=1000)
        folds = cast(Floats, cross_val_score(m, x[rows], y, cv=5, scoring="roc_auc"))
        skill = float(np.mean(folds))
        # A space no better than chance gets no say; the floor keeps the blend defined.
        weights[f] = max(skill - 0.5, 0.0) + 1e-3
        m.fit(x[rows], y)  # type: ignore[reportUnknownMemberType]
        proba = cast(Floats, m.predict_proba(x))  # type: ignore[reportUnknownMemberType]
        out[f] = proba[:, 1]
    total = sum(weights.values())
    out["all"] = np.sum([w * out[f] for f, w in weights.items()], axis=0) / total
    return out


def _log_path(root: Path) -> Path:
    return root / "artsy_log.jsonl"


def stack_order(keys: list[str]) -> list[str]:
    """A fixed shuffle (FNV-1a of the key): the same post keeps its place across reloads."""

    def h(s: str) -> int:
        x = 2166136261
        for c in s.encode():
            x = ((x ^ c) * 16777619) & 0xFFFFFFFF
        return x

    return sorted(keys, key=lambda k: (h(k), k))


def step(
    order: list[str],
    artsy: list[str],
    seen: list[str],
    exclude: list[str],
    n: int,
    root: Path = CONTENT,
    rng: random.Random | None = None,
) -> list[str]:
    """The next `n` posts: random from `order`, or picked by the model once it has learned."""
    rng = rng or random.Random()
    done = set(artsy) | set(seen) | set(exclude)
    v = views(root)
    t0 = time.perf_counter()
    s = scores(v, artsy, seen) if v is not None else None
    if s is not None:
        _fit.update(
            round=_fit["round"] + 1,
            artsy=len(artsy),
            seen=len(seen),
            seconds=round(time.perf_counter() - t0, 2),
            at=datetime.now(UTC).isoformat(timespec="seconds"),
        )
    index = v.index() if v is not None else {}
    cand = [k for k in index if k not in done]
    rows = np.array([index[k] for k in cand], dtype=int)
    names, weights = [k for k, _ in MIX], [w for _, w in MIX]
    picks: list[tuple[str, str]] = []
    taken: set[str] = set()
    for _ in range(n):
        kind = rng.choices(names, weights)[0] if s is not None else "random"
        key = None
        if s is not None and kind != "random" and cand:
            p = s["all"][rows]
            order_by = np.abs(p - 0.5) if kind == "unsure" else -p
            ranked = cast(list[int], np.argsort(order_by).tolist())
            key = next((cand[j] for j in ranked if cand[j] not in taken), None)
        if key is None:
            kind = "random"
            key = next((k for k in order if k not in done and k not in taken), None)
        if key is None:
            break
        taken.add(key)
        picks.append((key, kind))
    if s is not None:
        stamp = datetime.now(UTC).isoformat(timespec="seconds")
        with _log_path(root).open("a") as f:
            for key, kind in picks:
                if key in index:
                    row = {name: round(float(a[index[key]]), 4) for name, a in s.items()}
                    f.write(json.dumps({"t": stamp, "key": key, "kind": kind, "scores": row}))
                    f.write("\n")
    rng.shuffle(picks)
    return [k for k, _ in picks]


def _auc(pos: list[float], neg: list[float]) -> float:
    """Share of (flagged, passed) pairs the model orders right; ties count half."""
    p, q = np.array(pos)[:, None], np.array(neg)[None, :]
    return float(((p > q).sum() + 0.5 * (p == q).sum()) / (len(pos) * len(neg)))


def stats(artsy: list[str], seen: list[str], root: Path = CONTENT) -> dict[str, Any]:
    flagged, passed = set(artsy), set(seen)
    first: dict[str, dict[str, float]] = {}
    f = _log_path(root)
    if f.exists():
        for line in f.read_text().splitlines():
            r = cast(dict[str, Any], json.loads(line))
            key = str(r["key"])
            if r["kind"] == "random" and key not in first:
                first[key] = cast(dict[str, float], r["scores"])
    tested = [k for k in first if k in flagged or k in passed]
    pos = [k for k in tested if k in flagged]
    neg = [k for k in tested if k in passed]
    score: float | None = None
    spaces: list[dict[str, Any]] = []
    if len(tested) >= MIN_EVAL and pos and neg:
        score = _auc([first[k]["all"] for k in pos], [first[k]["all"] for k in neg])
        aucs = {sp: _auc([first[k][sp] for k in pos], [first[k][sp] for k in neg]) for sp in SPACES}
        spaces = [
            {"name": NAMES[sp], "score": a} for sp, a in sorted(aucs.items(), key=lambda t: -t[1])
        ]
    return {
        "flags": len(artsy),
        "seen": len(seen),
        "warmup": max(0, WARMUP - len(artsy)),
        "loading": views(root) is None,
        "fit": dict(_fit) if _fit["round"] else None,
        "tested": len(tested),
        "tested_flags": len(pos),
        "score": score,
        "spaces": spaces,
    }

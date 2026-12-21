"""Words the owner teaches by example: a stack per word that learns what he means, and reads it back.

Each word keeps its own labels in ~/.ytk/content/words/<slug>.yaml: posts he says the
word fits ("yes") and posts he moved past ("seen", weak negatives). A small logistic
model per space (four image encoders and the post's text vector) retrains on every
step; the blend weighs each space by its cross-validated skill, which also says what
kind of word it is (a look, a subject, or both). A page mixes random posts with posts
the blend is least sure of and most sure he says yes to. Scores are logged when a post
is served, before its label exists, so the score on random posts that later get a label
is an honest out-of-sample test.

The readback turns a learned word into language: the visible traits and the SigLIP 2
phrases that separate yes from seen, each against a label-shuffle null, the caption
words that lean his way, and the near misses.
"""

from __future__ import annotations

import json
import random
import re
import threading
import time
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from itertools import pairwise
from pathlib import Path
from typing import Any, cast

import numpy as np
import yaml
from numpy.typing import NDArray

from ytk.ui.themes import CONTENT

Floats = NDArray[np.float64]

SPACES = {"siglip2": "pooled", "dinov3": "cls", "radio": "summary", "csd": "style"}
NAMES = {
    "siglip2": "SigLIP 2 (meaning)",
    "dinov3": "DINOv3 (structure)",
    "radio": "C-RADIOv4 (both)",
    "csd": "CSD (style)",
    "text": "Text (speech, captions, descriptions)",
}
ALL_SPACES = [*SPACES, "text"]
TRAITS = {
    "brightness": "brighter",
    "contrast": "more contrast",
    "saturation": "more saturated color",
    "dark": "more of the frame near black",
    "warmth": "warmer color (red over blue)",
    "detail": "more fine detail and edges",
    "motion": "more change between frames",
}
DIMS = 128
WARMUP = 3  # yes (and seen) posts before the model picks; scripts/words_warmup.py: lift 2.1 at 3
# An answer also counts, faintly, for the posts two or more models place among its NEAR nearest.
# scripts/words_spread.py: +0.030 AUC at 5 answers a side, +0.015 at 10, nothing from 20 up.
SPREAD = 0.3  # of the answer's own weight, at four models agreeing
NEAR = 10
FADE = 10  # answers a side up to which the push is whole; it thins as 1/n past that
SOFT = 0.3  # a post skipped with the page weighs this much of a firm no
MIX = (("random", 8), ("unsure", 4), ("sure", 2))  # share of a page, out of 14
MIN_EVAL = 20  # tested posts before a score is shown
MIN_READ = 8  # yes and seen posts before traits and phrases are read back
SHUFFLES = 200
# Caption filler that would otherwise top any word's lean.
_STOP = {
    "the",
    "and",
    "for",
    "you",
    "your",
    "this",
    "that",
    "with",
    "what",
    "how",
    "from",
    "have",
    "just",
    "like",
    "are",
    "was",
    "not",
    "but",
    "all",
    "can",
    "its",
    "it's",
    "out",
    "now",
    "new",
    "get",
    "got",
    "one",
    "make",
    "made",
    "when",
    "here",
    "there",
    "they",
    "them",
    "their",
    "our",
    "about",
    "into",
    "more",
    "most",
    "some",
    "will",
    "would",
    "should",
    "could",
    "been",
    "being",
    "has",
    "had",
    "did",
    "does",
    "don't",
    "i'm",
    "you're",
    "next",
    "who",
    "why",
    "which",
    "then",
    "than",
    "also",
    "very",
    "too",
    "only",
    "even",
    "really",
    "much",
    "many",
}
_SLUG = re.compile(r"[^a-z0-9]+")
_KEY = re.compile(r"^[0-9a-f]{12}$")


def slug(name: str) -> str:
    return _SLUG.sub("-", name.lower()).strip("-")[:40]


# --- labels -----------------------------------------------------------------


def _dir(root: Path) -> Path:
    d = root / "words"
    d.mkdir(exist_ok=True)
    old = root / "artsy.yaml"
    if old.exists() and not (d / "artsy.yaml").exists():
        a = cast(dict[str, Any], yaml.safe_load(old.read_text()) or {})
        _write(d / "artsy.yaml", "artsy", a.get("artsy") or [], a.get("seen") or [], [])
        if (root / "artsy_log.jsonl").exists():
            (root / "artsy_log.jsonl").rename(d / "artsy.log.jsonl")
    return d


def _write(
    f: Path,
    name: str,
    yes: list[Any],
    seen: list[Any],
    no: list[Any],
    seed: Sequence[Any] = (),
    rev: int = 0,
) -> None:
    """One verdict per post: a yes outranks a firm no, which outranks a skip."""
    key = re.compile(r"^[0-9a-f]{12}$")

    def clean(keys: list[Any], taken: set[str]) -> list[str]:
        return [
            k for k in dict.fromkeys(str(k) for k in keys if key.match(str(k))) if k not in taken
        ]

    y = clean(yes, set())
    n = clean(no, set(y))
    s = clean(seen, set(y) | set(n))
    tmp = f.with_suffix(".yaml.tmp")
    d: dict[str, Any] = {"version": 1, "name": name, "rev": rev, "yes": y, "seen": s, "no": n}
    if seed:
        d["seed"] = clean(list(seed), set())
    tmp.write_text(yaml.dump(d, Dumper=_Dumper, sort_keys=False))
    tmp.replace(f)
    _scores.pop(str(f), None)


OTHER = "Other"  # the field a word sits in until it is filed


def fields(root: Path = CONTENT) -> dict[str, str]:
    """slug -> field, in the order _fields.yaml lists them (hand-edited: field: [slugs])."""
    # The leading underscore keeps the file out of the words: no slug starts with one.
    f = _dir(root) / "_fields.yaml"
    if not f.exists():
        return {}
    listed = cast(dict[str, Any], yaml.load(f.read_text(), Loader=_Loader) or {})
    return {
        str(s): str(name) for name, slugs in listed.items() for s in cast(list[Any], slugs or [])
    }


def list_words(root: Path = CONTENT) -> list[dict[str, Any]]:
    """Every word with its field, grouped in the order the fields file gives, Other last."""
    out: list[dict[str, Any]] = []
    filed = fields(root)
    for f in sorted(_dir(root).glob("*.yaml")):
        # The content drive is not Mac-formatted: Finder leaves ._<name> metadata files there.
        if f.name.startswith("."):
            continue
        try:
            w = load_word(f.stem, root)
        except KeyError:
            continue
        out.append(
            {
                "slug": f.stem,
                "name": w["name"],
                "yes": len(w["yes"]),
                "seen": len(w["seen"]),
                "field": filed.get(f.stem, OTHER),
            }
        )
    rank = {name: i for i, name in enumerate(dict.fromkeys(filed.values()))}
    at = {s: i for i, s in enumerate(filed)}
    out.sort(key=lambda x: (rank.get(x["field"], len(rank)), at.get(x["slug"], len(at))))
    return out


def create_word(name: str, root: Path = CONTENT, seed: Sequence[str] = ()) -> str:
    """A new word; `seed` is the order its stack starts in, until it has learned."""
    s = slug(name)
    if not s:
        raise ValueError("a word needs letters or digits")
    f = _dir(root) / f"{s}.yaml"
    if not f.exists():
        _write(f, name.strip(), [], [], [], seed)
    return s


# The C parser reads a word file ~8x faster; a word's seed holds every post key.
_Loader = getattr(yaml, "CSafeLoader", yaml.SafeLoader)
_Dumper = getattr(yaml, "CSafeDumper", yaml.SafeDumper)
_parsed: dict[str, tuple[tuple[int, int, int], dict[str, Any]]] = {}


def _read(f: Path) -> dict[str, Any]:
    """A word file, parsed once per change: the list is asked for after every click."""
    st = f.stat()
    stamp = (st.st_mtime_ns, st.st_size, st.st_ino)
    hit = _parsed.get(str(f))
    if hit is None or hit[0] != stamp:
        hit = (stamp, cast(dict[str, Any], yaml.load(f.read_text(), Loader=_Loader) or {}))
        _parsed[str(f)] = hit
    return hit[1]


def load_word(s: str, root: Path = CONTENT) -> dict[str, Any]:
    f = _dir(root) / f"{s}.yaml"
    if not slug(s) == s or not f.exists():
        raise KeyError(s)
    d = _read(f)
    return {
        "name": str(d.get("name") or s),
        "yes": [str(k) for k in cast(list[Any], d.get("yes") or [])],
        "seen": [str(k) for k in cast(list[Any], d.get("seen") or [])],
        "no": [str(k) for k in cast(list[Any], d.get("no") or [])],
        "seed": [str(k) for k in cast(list[Any], d.get("seed") or [])],
        "rev": int(d.get("rev") or 0),
    }


class Stale(Exception):
    """The labels were read before another save: writing them would undo that save."""

    def __init__(self, current: dict[str, Any]) -> None:
        super().__init__("this word was saved from somewhere else since")
        self.current = current


_saving = threading.Lock()


def save_word(
    s: str, yes: Any, seen: Any, root: Path = CONTENT, no: Any = None, rev: int | None = None
) -> dict[str, Any]:
    """Replace a word's labels; with `rev`, only if no other save landed since that revision."""
    if not isinstance(yes, list) or not isinstance(seen, list):
        raise ValueError("yes and seen must be lists")
    with _saving:
        w = load_word(s, root)
        if rev is not None and rev != w["rev"]:
            raise Stale({k: w[k] for k in ("yes", "seen", "no", "rev")})
        # A page loaded before firm noes existed does not send them: keep the stored ones.
        firm = cast(list[Any], no) if isinstance(no, list) else w["no"]
        _write(
            _dir(root) / f"{s}.yaml",
            w["name"],
            cast(list[Any], yes),
            cast(list[Any], seen),
            firm,
            w["seed"],
            w["rev"] + 1,
        )
        d = load_word(s, root)
    return {"yes": d["yes"], "seen": d["seen"], "no": d["no"], "rev": d["rev"]}


_creators: dict[str, dict[str, str]] = {}


def _people(root: Path) -> dict[str, str]:
    """handle -> person, from the hand-written creators.yaml (person: [handles, on any site])."""
    f = root / "creators.yaml"
    if not f.is_file():
        return {}
    listed = cast(dict[str, Any], yaml.safe_load(f.read_text()) or {})
    return {str(h): str(person) for person, hs in listed.items() for h in cast(list[Any], hs or [])}


def creators(root: Path = CONTENT) -> dict[str, str]:
    """Each post's creator: the handle the download recorded, or the person it is listed under."""
    handles = _creators.get(str(root))
    if handles is None:
        handles = {}
        for f in root.glob("*/read.json"):
            if not f.name.startswith("._"):
                who = str(cast(dict[str, Any], json.loads(f.read_text())).get("author") or "")
                if who:
                    handles[f.parent.name] = who
        _creators[str(root)] = handles
    people = _people(root)
    return {k: people.get(h, h) for k, h in handles.items()}


# --- vectors and traits -----------------------------------------------------


@dataclass
class Views:
    keys: list[str]
    spaces: dict[str, Floats]  # DIMS principal axes, standardized
    siglip: Floats  # unit frame-mean SigLIP 2 vectors, full width, for phrase matching
    traits: Floats  # one column per TRAITS entry; NaN where a trait does not apply

    def index(self) -> dict[str, int]:
        return {k: i for i, k in enumerate(self.keys)}


def _unit(x: Floats) -> Floats:
    return x / np.linalg.norm(x, axis=-1, keepdims=True).clip(1e-9)


def _num(p: Path) -> int:
    return int(re.findall(r"\d+", p.stem)[-1])


def _images(post: Path) -> list[Path]:
    num = _num
    return sorted((post / "frames").glob("f-*.jpg"), key=num) + sorted(
        post.glob("slide-*.webp"), key=num
    )


def _traits(post: Path) -> list[float]:
    """The TRAITS columns for one post, averaged over its frames and slides."""
    from PIL import Image

    rows: list[list[float]] = []
    grays: list[Floats] = []
    for p in _images(post):
        if p.name.startswith("._"):
            continue
        with Image.open(p) as im:
            im.draft("RGB", (160, 160))
            rgb = np.asarray(im.convert("RGB").resize((96, 96)), dtype=np.float64) / 255
        lum = rgb @ np.array([0.299, 0.587, 0.114])
        mx, mn = rgb.max(2), rgb.min(2)
        sat = np.where(mx > 0, (mx - mn) / np.maximum(mx, 1e-9), 0.0)
        gy, gx = np.gradient(lum)
        rows.append(
            [
                float(lum.mean()),
                float(lum.std()),
                float(sat.mean()),
                float((lum < 0.12).mean()),
                float((rgb[..., 0] - rgb[..., 2]).mean()),
                float(np.hypot(gx, gy).mean()),
            ]
        )
        grays.append(lum)
    if not rows:
        return [float("nan")] * len(TRAITS)
    frames = (post / "frames").exists() and not list(post.glob("slide-*.webp"))
    motion = (
        float(np.mean([np.abs(a - b).mean() for a, b in pairwise(grays)]))
        if frames and len(grays) > 1
        else float("nan")
    )
    return [*np.mean(rows, 0).tolist(), motion]


def build_views(root: Path = CONTENT) -> Views:
    """Every post with all five spaces: frame means, centered, cut to DIMS axes; plus traits."""
    keys: list[str] = []
    rows: dict[str, list[Floats]] = {f: [] for f in ALL_SPACES}
    traits: list[list[float]] = []
    posts = sorted(root.glob("*/views"))
    t0 = time.monotonic()
    for n, d in enumerate(posts, 1):
        if n % 200 == 0 or n == len(posts):
            rate = n / max(time.monotonic() - t0, 1e-9)
            left = (len(posts) - n) / rate / 60
            print(
                f"words cache: {n}/{len(posts)} posts, {rate:.1f}/s, {left:.0f} min left",
                flush=True,
            )
        post = d.parent
        if not (post / "vectors.npz").exists() or not all(
            (d / f"{f}.npz").exists() for f in SPACES
        ):
            continue
        keys.append(post.name)
        for f, k in SPACES.items():
            frames = np.asarray(np.load(d / f"{f}.npz")[k], dtype=np.float64)
            rows[f].append(_unit(frames).mean(0))
        rows["text"].append(np.asarray(np.load(post / "vectors.npz")["content"], dtype=np.float64))
        traits.append(_traits(post))
    spaces: dict[str, Floats] = {}
    for f in ALL_SPACES:
        if len(keys) < 2:
            spaces[f] = np.zeros((len(keys), DIMS))
            continue
        x = _unit(np.stack(rows[f]))
        x = _unit(x - x.mean(0))
        svd = np.linalg.svd(x - x.mean(0), full_matrices=False)  # type: ignore[reportUnknownVariableType]
        u, s = svd[0], svd[1]
        z: Floats = u[:, :DIMS] * s[:DIMS]
        spaces[f] = z / z.std(0).clip(1e-6)
    siglip = _unit(np.stack(rows["siglip2"])) if keys else np.zeros((0, 1))
    t = np.array(traits, dtype=np.float64).reshape(len(keys), len(TRAITS))
    # Typed Any: numpy's stubs read a dict[str, array] spread as maybe allow_pickle.
    arrays: dict[str, Any] = {
        "keys": np.array(keys),
        "siglip_full": siglip.astype(np.float32),
        "traits": t,
        **spaces,
    }
    np.savez(root / "words_views.npz", **arrays)
    return Views(keys, spaces, siglip, t)


_lock = threading.Lock()
_views: Views | None = None
_building = False
_fits: dict[str, dict[str, Any]] = {}  # each word's last retrain, shown on the page


def _load(root: Path) -> Views | None:
    f = root / "words_views.npz"
    if not f.exists():
        return None
    z = np.load(f)
    return Views(
        [str(k) for k in z["keys"]],
        {s: np.asarray(z[s], dtype=np.float64) for s in ALL_SPACES},
        np.asarray(z["siglip_full"], dtype=np.float64),
        np.asarray(z["traits"], dtype=np.float64),
    )


def _stale(root: Path) -> bool:
    """True when a post's vectors or views arrived after the cache was written."""
    f = root / "words_views.npz"
    if not f.exists():
        return True
    built = f.stat().st_mtime
    for d in root.glob("*/views"):
        v = d.parent / "vectors.npz"
        if d.stat().st_mtime > built or (v.exists() and v.stat().st_mtime > built):
            return True
    return False


def views(root: Path = CONTENT, wait: bool = False) -> Views | None:
    """The cached vectors, rebuilt in the background when posts arrived since (unless `wait`).

    A stale cache keeps serving until its rebuild lands.
    """
    global _views, _building
    with _lock:
        if _views is not None or _building:
            return _views
        _views = _load(root)
        _building = True

    def build() -> None:
        global _views, _building
        try:
            if not _stale(root):
                return
            v = build_views(root)
            with _lock:
                _views = v
        finally:
            _building = False

    if wait:
        build()
        return _views
    threading.Thread(target=build, daemon=True).start()
    return _views


def reset() -> None:
    global _views, _building, _kin
    with _lock:
        _views, _building, _kin = None, False, None
        _fits.clear()
        _texts.clear()
        _creators.clear()
        _scores.clear()
        _parsed.clear()


# --- the model --------------------------------------------------------------


@dataclass
class Fit:
    proba: dict[str, Floats]  # per space and "all"
    skill: dict[str, float]  # cross-validated AUC per space


def fit(v: Views, yes: list[str], seen: list[str], no: Sequence[str] = ()) -> Fit | None:
    """Every post's probability of a yes, per space and blended; None before WARMUP."""
    from sklearn.linear_model import LogisticRegression  # type: ignore[reportMissingTypeStubs]
    from sklearn.model_selection import (  # type: ignore[reportMissingTypeStubs]
        cross_val_score,  # type: ignore[reportUnknownVariableType]
    )

    index = v.index()
    pos = [index[k] for k in yes if k in index]
    soft = [index[k] for k in seen if k in index]
    firm = [index[k] for k in no if k in index]
    neg = soft + firm
    if len(pos) < WARMUP or len(neg) < WARMUP:
        return None
    rows = np.array(pos + neg)
    y = np.r_[np.ones(len(pos)), np.zeros(len(neg))]
    # Yes and no carry equal total weight; within no, a skip counts SOFT of a firm one.
    raw = np.r_[np.full(len(soft), SOFT), np.ones(len(firm))]
    weight = np.r_[np.full(len(pos), 0.5 / len(pos)), 0.5 * raw / raw.sum()] * len(rows)
    proba: dict[str, Floats] = {}
    skill: dict[str, float] = {}
    more, more_y, more_w = _spread(v, rows, y, weight)
    for f in ALL_SPACES:
        x = v.spaces[f]
        m = LogisticRegression(alpha=10.0, max_iter=1000)
        # skill is measured on real answers alone; pushed neighbors only join the final fit
        folds = cast(
            Floats,
            cross_val_score(
                m,
                x[rows],
                y,
                cv=min(5, len(pos), len(neg)),
                scoring="roc_auc",
                params={"sample_weight": weight},
            ),
        )
        skill[f] = float(np.mean(folds))
        m.fit(  # type: ignore[reportUnknownMemberType]
            x[np.r_[rows, more]], np.r_[y, more_y], sample_weight=np.r_[weight, more_w]
        )
        proba[f] = cast(Floats, m.predict_proba(x))[:, 1]  # type: ignore[reportUnknownMemberType]
    # A space no better than chance gets no say; the floor keeps the blend defined.
    weights = {f: max(s - 0.5, 0.0) + 1e-3 for f, s in skill.items()}
    total = sum(weights.values())
    proba["all"] = np.sum([w * proba[f] for f, w in weights.items()], axis=0) / total
    return Fit(proba, skill)


def _spread(
    v: Views, rows: NDArray[np.intp], y: Floats, weight: Floats
) -> tuple[NDArray[np.intp], Floats, Floats]:
    """The unanswered posts near each answer, with the answer's label at a fraction of its weight."""
    table = _kin_of(v)
    sides = min(int(y.sum()), int(len(y) - y.sum()))
    if table is None or sides == 0:
        return np.zeros(0, dtype=np.intp), np.zeros(0), np.zeros(0)
    scale = SPREAD * min(1.0, FADE / sides) / len(KIN)
    taken = set(rows.tolist())
    at: list[int] = []
    label: list[float] = []
    share: list[float] = []
    for i, yi, wi in zip(rows.tolist(), y.tolist(), weight.tolist(), strict=True):
        votes: dict[int, int] = {}
        for near in table["near"].values():
            for j in near[i][:NEAR]:
                votes[j] = votes.get(j, 0) + 1
        for j, n in votes.items():
            if n >= 2 and j not in taken:
                at.append(j)
                label.append(yi)
                share.append(wi * scale * n)
    return np.array(at, dtype=np.intp), np.array(label), np.array(share)


# a word's reading, kept until its file or the vectors change; callers must not alter it
_scores: dict[str, tuple[tuple[int, int], dict[str, Any]]] = {}


def scores(s: str, root: Path = CONTENT) -> dict[str, Any]:
    """Every post's probability for a word, blended and per model, and what the model lacks."""
    w = load_word(s, root)
    v = views(root)
    f = _dir(root) / f"{s}.yaml"
    stamp = (f.stat().st_mtime_ns, id(v))
    hit = _scores.get(str(f))
    if hit is not None and hit[0] == stamp:
        return hit[1]
    model = fit(v, w["yes"], w["seen"], w["no"]) if v is not None else None
    out: dict[str, Any] = {
        "name": w["name"],
        "yes": w["yes"],
        "seen": w["seen"],
        "no": w["no"],
        "p": {},
        "order": [],
        "by": {},
        "skill": {},
        "more_yes": max(0, WARMUP - len(w["yes"])),
        "more_not": max(0, WARMUP - len(w["seen"]) - len(w["no"])),
    }
    if model is None or v is None:
        return out
    out["p"] = dict(zip(v.keys, np.round(model.proba["all"], 3).tolist(), strict=True))
    out["order"] = v.keys
    out["by"] = {f: np.round(model.proba[f], 2).tolist() for f in ALL_SPACES}
    out["skill"] = {f: round(a, 3) for f, a in model.skill.items()}
    _scores[str(f)] = (stamp, out)
    return out


def warm(root: Path = CONTENT) -> None:
    """Read the vectors, the nearest posts and every word once, off the caller's thread."""

    def run() -> None:
        try:
            if views(root) is None:
                return
            kin(root)
            for w in list_words(root):
                scores(w["slug"], root)
        except Exception as exc:  # a cold page is slower, not broken
            print(f"words.warm: {exc!r}", flush=True)

    threading.Thread(target=run, daemon=True).start()


# --- kin: each post's nearest posts, one list per model ------------------------

KIN = {"subject": "siglip2", "structure": "dinov3", "style": "csd", "words": "text"}
_kin: tuple[tuple[int, int, int], dict[str, Any]] | None = None


def kin(root: Path = CONTENT, k: int = 12, among: int = 20) -> dict[str, Any] | None:
    """Each post's k nearest posts as each model sees them, and how far the image models agree.

    `agree` is the share of a post's `among` nearest that two image models have in common,
    averaged over the three pairs: 1 when they pick the same neighbors, 0 when none are shared.
    """
    v = views(root)
    return None if v is None else _kin_of(v, k, among)


def _kin_of(v: Views, k: int = 12, among: int = 20) -> dict[str, Any] | None:
    global _kin
    if len(v.keys) <= among:
        return None
    if _kin is not None and _kin[0] == (id(v), k, among):
        return _kin[1]
    near: dict[str, NDArray[np.intp]] = {}
    for name, space in KIN.items():
        x = _unit(v.spaces[space])
        sim = x @ x.T
        np.fill_diagonal(sim, -np.inf)
        top = np.argpartition(-sim, among, axis=1)[:, :among]
        near[name] = np.take_along_axis(
            top, np.argsort(-np.take_along_axis(sim, top, axis=1), axis=1), axis=1
        )
    sets = {
        name: [set(r.tolist()) for r in near[name]] for name in ("subject", "structure", "style")
    }
    pairs = (("subject", "structure"), ("subject", "style"), ("structure", "style"))
    agree = [
        float(np.mean([len(sets[a][i] & sets[b][i]) / among for a, b in pairs]))
        for i in range(len(v.keys))
    ]
    out = {
        "keys": v.keys,
        "near": {name: rows[:, :k].tolist() for name, rows in near.items()},
        "agree": np.round(agree, 3).tolist(),
    }
    _kin = ((id(v), k, among), out)
    return out


def judge(s: str, key: str, verdict: str, root: Path = CONTENT) -> None:
    """One post's verdict for a word: yes, no, seen (a skip) or clear."""
    if verdict not in ("yes", "no", "seen", "clear") or not _KEY.match(key):
        raise ValueError("bad verdict or post")
    w = load_word(s, root)
    kept = {name: [k for k in w[name] if k != key] for name in ("yes", "seen", "no")}
    if verdict != "clear":
        kept[verdict].append(key)
    save_word(s, kept["yes"], kept["seen"], root, no=kept["no"])


def _log(root: Path, s: str) -> Path:
    return _dir(root) / f"{s}.log.jsonl"


def stack_order(keys: list[str]) -> list[str]:
    """A fixed shuffle (FNV-1a of the key): the same post keeps its place across reloads."""

    def h(s: str) -> int:
        x = 2166136261
        for c in s.encode():
            x = ((x ^ c) * 16777619) & 0xFFFFFFFF
        return x

    return sorted(keys, key=lambda k: (h(k), k))


def step(
    word: str,
    order: list[str],
    yes: list[str],
    seen: list[str],
    exclude: list[str],
    n: int,
    root: Path = CONTENT,
    rng: random.Random | None = None,
    no: Sequence[str] = (),
    seed: Sequence[str] = (),
) -> list[str]:
    """The next `n` posts: random from `order`, or picked by the model once it has learned.

    Until then a seeded word serves its seed first. Afterwards the seed is ignored, so the
    posts that test the model stay a fair draw.
    """
    rng = rng or random.Random()
    done = set(yes) | set(seen) | set(no) | set(exclude)
    v = views(root)
    t0 = time.perf_counter()
    model = fit(v, yes, seen, no) if v is not None and n else None
    if model is not None:
        last = _fits.get(word, {"round": 0})
        _fits[word] = {
            "round": last["round"] + 1,
            "yes": len(yes),
            "seen": len(seen),
            "no": len(no),
            "seconds": round(time.perf_counter() - t0, 2),
            "at": datetime.now(UTC).isoformat(timespec="seconds"),
        }
    # Only posts the page can draw: a pick it cannot show silently shrinks the page.
    drawable = set(order)
    pool = [*(k for k in seed if k in drawable), *order] if model is None else order
    index = v.index() if v is not None else {}
    cand = [k for k in index if k not in done and k in drawable]
    rows = np.array([index[k] for k in cand], dtype=int)
    names, weights = [k for k, _ in MIX], [w for _, w in MIX]
    picks: list[tuple[str, str]] = []
    taken: set[str] = set()
    for _ in range(n):
        kind = rng.choices(names, weights)[0] if model is not None else "random"
        key = None
        if model is not None and kind != "random" and cand:
            p = model.proba["all"][rows]
            order_by = np.abs(p - 0.5) if kind == "unsure" else -p
            ranked = cast(list[int], np.argsort(order_by).tolist())
            key = next((cand[j] for j in ranked if cand[j] not in taken), None)
        if key is None:
            kind = "random"
            key = next((k for k in pool if k not in done and k not in taken), None)
        if key is None:
            break
        taken.add(key)
        picks.append((key, kind))
    if model is not None:
        stamp = datetime.now(UTC).isoformat(timespec="seconds")
        with _log(root, word).open("a") as f:
            for key, kind in picks:
                if key in index:
                    i = index[key]
                    row = {s: round(float(a[i]), 4) for s, a in model.proba.items()}
                    f.write(json.dumps({"t": stamp, "key": key, "kind": kind, "scores": row}))
                    f.write("\n")
    rng.shuffle(picks)
    return [k for k, _ in picks]


def _auc(pos: list[float], neg: list[float]) -> float:
    """Share of (yes, passed) pairs the model orders right; ties count half."""
    p, q = np.array(pos)[:, None], np.array(neg)[None, :]
    return float(((p > q).sum() + 0.5 * (p == q).sum()) / (len(pos) * len(neg)))


def stats(
    word: str, yes: list[str], seen: list[str], root: Path = CONTENT, no: Sequence[str] = ()
) -> dict[str, Any]:
    flagged, passed = set(yes), set(seen) | set(no)
    first: dict[str, dict[str, float]] = {}
    f = _log(root, word)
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
        aucs = {
            sp: _auc([first[k][sp] for k in pos], [first[k][sp] for k in neg])
            for sp in ALL_SPACES
            if all(sp in first[k] for k in tested)
        }
        spaces = [
            {"name": NAMES[sp], "score": a} for sp, a in sorted(aucs.items(), key=lambda t: -t[1])
        ]
    return {
        "yes": len(yes),
        "seen": len(seen),
        "no": len(no),
        "warmup": max(0, WARMUP - len(yes)),
        "loading": views(root) is None,
        "fit": _fits.get(word),
        "tested": len(tested),
        "tested_yes": len(pos),
        "score": score,
        "spaces": spaces,
    }


# --- the readback -----------------------------------------------------------


def _rank_auc(
    x: Floats, pos: NDArray[np.int_], neg: NDArray[np.int_], shuffles: int, seed: int
) -> tuple[Floats, float]:
    """AUC of yes over seen for every column of `x`, and the 95th percentile of the shuffle null.

    Ranks are taken once per column over the labeled rows (NaN rows left out of that column);
    a shuffle only reassigns which rows are yes, so it costs one matrix product. The null is
    of the largest |AUC - 0.5| across all columns, so a column clears it only if it beats
    what the best of many unrelated columns reaches by chance.
    """
    from scipy.stats import rankdata  # type: ignore[reportMissingTypeStubs]

    sub = x[np.r_[pos, neg]]
    ok = ~np.isnan(sub)
    ranks = np.zeros_like(sub)
    for j in range(sub.shape[1]):
        keep = ok[:, j]
        # Ties share their average rank; row order would otherwise decide them.
        ranks[keep, j] = rankdata(sub[keep, j], method="average")
    okf = ok.astype(np.float64)

    def aucs(is_yes: NDArray[np.bool_]) -> Floats:
        y = is_yes.astype(np.float64)
        a = y @ okf
        b = (1 - y) @ okf
        with np.errstate(invalid="ignore", divide="ignore"):
            return (y @ ranks - a * (a + 1) / 2) / (a * b)

    truth = np.r_[np.ones(len(pos), bool), np.zeros(len(neg), bool)]
    real = aucs(truth)
    rng = np.random.default_rng(seed)
    null = [
        float(np.nanmax(np.abs(aucs(cast(NDArray[np.bool_], rng.permutation(truth))) - 0.5)))
        for _ in range(shuffles)
    ]
    return real, float(np.quantile(null, 0.95))


def _phrases(root: Path) -> tuple[list[str], Floats] | None:
    f = root / "siglip2_look_words.npz"
    if not f.exists():
        return None
    z = np.load(f)
    return [str(p) for p in z["prompts"]], np.asarray(z["text"], dtype=np.float64)


def rank_like(
    v: Views, phrases: Sequence[str], among: Sequence[str], root: Path = CONTENT
) -> list[str]:
    """`among`, the posts most like the look phrases first: a starting order for a new word."""
    ph = _phrases(root)
    if ph is None:
        raise FileNotFoundError("no look phrase vectors")
    prompts, text = ph
    cols = [prompts.index(p) for p in phrases]
    index = v.index()
    keys = [k for k in among if k in index]
    sims = v.siglip[[index[k] for k in keys]] @ _unit(text).T
    # Against the post's own mean, as in the readback: a busy frame is close to every phrase.
    score = (sims - sims.mean(1, keepdims=True))[:, cols].mean(1)
    return [keys[int(i)] for i in np.argsort(-score)]


# --- a starting order found by searching for the word ------------------------

_texts: dict[Path, tuple[list[str], Floats]] = {}


def _content(root: Path) -> tuple[list[str], Floats]:
    """Every post's unit content vector (speech, captions, frame descriptions), full width."""
    if root not in _texts:
        keys = sorted(
            p.name for p in root.iterdir() if _KEY.match(p.name) and (p / "vectors.npz").exists()
        )
        rows = [np.asarray(np.load(root / k / "vectors.npz")["content"], np.float64) for k in keys]
        _texts[root] = (keys, _unit(np.stack(rows)))
    return _texts[root]


def seed_by_search(
    s: str, query: Sequence[float], labels: dict[str, str], root: Path = CONTENT
) -> list[str]:
    """Store, as the word's seed, all posts ranked by how well their content matches `query`.

    `query` is the word embedded as a search query by the model that embedded the posts.
    Posts whose caption contains the word go first.
    """
    w = load_word(s, root)
    keys, x = _content(root)
    q = np.asarray(query, np.float64)
    score = x @ (q / np.linalg.norm(q))
    order = [keys[int(i)] for i in np.argsort(-score)]
    name = w["name"].lower()
    named = [k for k in order if name in labels.get(k, "").lower()]
    first = set(named)
    order = [*named, *(k for k in order if k not in first)]
    with _saving:
        # Re-read: a page may have saved labels while the search ran. A seed is not a label
        # change, so the revision stays.
        w = load_word(s, root)
        _write(_dir(root) / f"{s}.yaml", w["name"], w["yes"], w["seen"], w["no"], order, w["rev"])
    return order


# --- looks: the lights a word comes in ---------------------------------------


def _looks_file(s: str, root: Path) -> Path:
    return _dir(root) / f"{s}.looks.json"


def _look_only(v: Views) -> Floats:
    """Unit style vectors with what the subject predicts of them taken out."""
    subject, style = v.spaces["siglip2"], v.spaces["csd"]
    # Ridge by hand; both spaces are standardized, so no intercept is needed.
    gram = subject.T @ subject + 10.0 * np.eye(subject.shape[1], dtype=subject.dtype)
    return _unit(style - subject @ np.linalg.solve(gram, subject.T @ style))


def looks(s: str, root: Path = CONTENT, n: int = 12) -> dict[str, Any]:
    """Each named look of a word: posts that fit it, beside skipped posts with the same look."""
    f = _looks_file(s, root)
    v = views(root)
    if not f.exists() or v is None:
        return {"question": "", "looks": []}
    d = cast(dict[str, Any], json.loads(f.read_text()))
    w = load_word(s, root)
    index = v.index()
    u = _look_only(v)
    skipped = [k for k in w["seen"] if k in index]
    notes = cast(dict[str, Any], d.get("notes") or {})
    out: list[dict[str, Any]] = []
    for name, members in cast(dict[str, list[str]], d["looks"]).items():
        keys = [k for k in members if k in index]
        if not keys:
            continue
        center = u[[index[k] for k in keys]].mean(0)

        def nearest(among: list[str], center: Floats = center) -> list[str]:
            return sorted(among, key=lambda k: -float(u[index[k]] @ center))[:n]

        out.append(
            {
                "name": name,
                # Every member, so each can be ruled on; the skipped row is a sample.
                "fits": sorted(keys, key=lambda k, c=center: -float(u[index[k]] @ c)),
                "skipped": nearest(skipped),
                "note": notes.get(name) or {},
            }
        )
    return {"question": str(d.get("question") or ""), "looks": out}


def set_look_member(s: str, look: str, key: str, member: bool, root: Path = CONTENT) -> None:
    """Put one post in a look or take it out; what was taken out is kept, to undo and to learn from."""
    f = _looks_file(s, root)
    d = cast(dict[str, Any], json.loads(f.read_text()))
    if look not in d["looks"] or not _KEY.match(key):
        raise KeyError(look)
    keys = [k for k in cast(list[str], d["looks"][look]) if k != key]
    gone = [
        k for k in cast(list[str], d.setdefault("removed", {}).setdefault(look, [])) if k != key
    ]
    (keys if member else gone).append(key)
    d["looks"][look], d["removed"][look] = keys, gone
    tmp = f.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(d, indent=1, ensure_ascii=False))
    tmp.replace(f)


def save_look_note(s: str, look: str, agree: Any, note: Any, root: Path = CONTENT) -> None:
    """The owner's answer on one look: whether the question holds, and what else is true."""
    f = _looks_file(s, root)
    d = cast(dict[str, Any], json.loads(f.read_text()))
    if look not in d["looks"]:
        raise KeyError(look)
    d.setdefault("notes", {})[look] = {
        "agree": agree if isinstance(agree, bool) else None,
        "note": str(note or "")[:2000],
        "at": datetime.now(UTC).isoformat(timespec="seconds"),
    }
    tmp = f.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(d, indent=1, ensure_ascii=False))
    tmp.replace(f)


def _caption_words(labels: dict[str, str], yes: list[str], seen: list[str]) -> list[dict[str, Any]]:
    """Caption words that lean toward yes: log-odds with an informative prior (Monroe et al. 2008)."""
    tok = re.compile(r"[a-z][a-z']{2,}")

    def counts(keys: list[str]) -> dict[str, int]:
        c: dict[str, int] = {}
        for k in keys:
            for w in set(tok.findall(labels.get(k, "").lower())):
                c[w] = c.get(w, 0) + 1
        return c

    a, b = counts(yes), counts(seen)
    prior = {w: a.get(w, 0) + b.get(w, 0) for w in set(a) | set(b)}
    na, nb, n0 = sum(a.values()), sum(b.values()), sum(prior.values())
    out: list[dict[str, Any]] = []
    for w, p in prior.items():
        if p < 3 or w in _STOP:
            continue
        ya, yb = a.get(w, 0) + p, b.get(w, 0) + p
        delta = np.log(ya / (na + n0 - ya)) - np.log(yb / (nb + n0 - yb))
        z = delta / np.sqrt(1 / ya + 1 / yb)
        out.append({"word": w, "z": round(float(z), 2), "yes": a.get(w, 0), "seen": b.get(w, 0)})
    return sorted(out, key=lambda r: -r["z"])[:12]


def readback(
    word: str,
    yes: list[str],
    seen: list[str],
    labels: dict[str, str],
    root: Path = CONTENT,
    top: int = 6,
    no: Sequence[str] = (),
) -> dict[str, Any]:
    """What the word seems to mean so far, in words, numbers and examples."""
    v = views(root)
    out: dict[str, Any] = {
        "ready": False,
        "need": max(0, MIN_READ - len(yes)),
        "spaces": [],
        "traits": [],
        "phrases": [],
        "unlike": [],
        "captions": _caption_words(labels, yes, [*seen, *no]),
        "near_misses": [],
        "next": [],
        "next_scores": [],
        "likely": 0,
        "unjudged": 0,
        "null": None,
    }
    if v is None:
        out["loading"] = True
        return out
    index = v.index()
    pos = np.array([index[k] for k in yes if k in index], dtype=int)
    skipped = np.array([index[k] for k in seen if k in index], dtype=int)
    neg = np.r_[skipped, np.array([index[k] for k in no if k in index], dtype=int)].astype(int)
    if len(pos) < MIN_READ or len(neg) < MIN_READ:
        return out
    out["ready"] = True
    # The model needs WARMUP of each; until then there is no ranking to show.
    out["more_yes"] = max(0, WARMUP - len(yes))
    out["more_not"] = max(0, WARMUP - len(seen) - len(no))
    names = list(TRAITS)
    t_auc, t_null = _rank_auc(v.traits, pos, neg, SHUFFLES, 0)
    yes_med = np.nanmedian(v.traits[pos], 0)
    seen_med = np.nanmedian(v.traits[neg], 0)
    out["traits"] = sorted(
        (
            {
                "trait": names[j],
                "more": TRAITS[names[j]],
                "auc": round(float(t_auc[j]), 3),
                "yes": round(float(yes_med[j]), 3),
                "seen": round(float(seen_med[j]), 3),
                "clear": bool(abs(t_auc[j] - 0.5) > t_null),
            }
            for j in range(len(names))
            if not np.isnan(t_auc[j])
        ),
        key=lambda r: -abs(float(r["auc"]) - 0.5),
    )
    ph = _phrases(root)
    if ph is not None:
        prompts, text = ph
        sims = v.siglip @ _unit(text).T
        # A full-frame picture sits closer to every phrase than a talking head does; scoring
        # against the post's own mean keeps that lift from clearing most of the vocabulary.
        rel = sims - sims.mean(1, keepdims=True)
        p_auc, p_null = _rank_auc(rel, pos, neg, SHUFFLES, 1)
        order = np.argsort(-p_auc)

        def row(j: int) -> dict[str, Any]:
            clear = abs(p_auc[j] - 0.5) > p_null
            return {"phrase": prompts[j], "auc": round(float(p_auc[j]), 3), "clear": bool(clear)}

        out["phrases"] = [row(int(j)) for j in order[:10]]
        out["unlike"] = [row(int(j)) for j in order[::-1][:6]]
        out["null"] = round(0.5 + p_null, 3)
    model = fit(v, yes, seen, no)
    if model is not None:
        out["spaces"] = [
            {"name": NAMES[s], "skill": round(a, 3)}
            for s, a in sorted(model.skill.items(), key=lambda t: -t[1])
        ]
        p = model.proba["all"]
        # Only skips can be near misses: a firm no is settled.
        seen_rows = skipped[np.argsort(-p[skipped])][:12]
        out["near_misses"] = [v.keys[i] for i in seen_rows]
        labeled = set(yes) | set(seen) | set(no)
        ranked = [int(i) for i in np.argsort(-p) if v.keys[i] not in labeled]
        out["next"] = [v.keys[i] for i in ranked[:top]]
        out["next_scores"] = [round(float(p[i]), 3) for i in ranked[:top]]
        # Above even odds under balanced classes: a size for the word, not a calibrated count.
        out["likely"] = sum(1 for i in ranked if p[i] > 0.5)
        out["unjudged"] = len(ranked)
    return out


# --- a patch of the field: what a handful of posts share -----------------------


def shared(
    keys: Sequence[str], labels: dict[str, str], root: Path = CONTENT, rest: int = 400
) -> dict[str, Any]:
    """What a handful of posts have in common that a sample of the others does not.

    Phrases, traits and caption words are the readback's, with the handful as yes and the
    sample as not. `held` says which model keeps them together: how well nearness to their
    middle (each member measured against the middle of the others) tells them from the rest.
    """
    v = views(root)
    out: dict[str, Any] = {"n": 0, "ready": False, "phrases": [], "captions": [], "held": []}
    out.update(traits=[], traits_less=[])
    if v is None:
        return out
    index = v.index()
    mine = sorted({index[k] for k in keys if k in index})
    out["n"] = len(mine)
    if len(mine) < MIN_READ:
        return out
    inside = set(mine)
    pool = np.array([i for i in range(len(v.keys)) if i not in inside])
    others = np.random.default_rng(0).choice(pool, min(rest, len(pool)), replace=False)
    read = readback(
        "", [v.keys[i] for i in mine], [v.keys[int(i)] for i in others], labels, root, top=1
    )
    rows = np.array(mine)
    held: list[dict[str, Any]] = []
    for name, space in KIN.items():
        x = _unit(v.spaces[space])
        total = x[rows].sum(0)
        # a member is measured against the others' middle, or it would vouch for itself
        own = (x[rows] * _unit(total - x[rows])).sum(1)
        far = x[others] @ _unit(total[None])[0]
        held.append({"by": name, "auc": round(_auc(own.tolist(), far.tolist()), 3)})
    out.update(
        ready=True,
        phrases=[r["phrase"] for r in read["phrases"] if r["clear"]][:6],
        traits=[r["more"] for r in read["traits"] if r["clear"] and r["auc"] > 0.5],
        traits_less=[r["trait"] for r in read["traits"] if r["clear"] and r["auc"] < 0.5],
        captions=[r["word"] for r in read["captions"] if r["z"] > 1.5][:8],
        held=sorted(held, key=lambda r: -r["auc"]),
    )
    return out

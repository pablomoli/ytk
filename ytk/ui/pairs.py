"""Pairs: two saved posts on one subject, and which of them is kept for how it looks.

The queue is drawn once and frozen before any answer; answers are an append-only log.
Nothing measured is served while a sitting runs: the readout opens when the queue is done.
"""

from __future__ import annotations

import json
import math
import random
import re
import shutil
import subprocess
import threading
import time
import uuid
import warnings
from collections import Counter
from collections.abc import Sequence
from pathlib import Path
from typing import Any, cast

import numpy as np
from numpy.typing import NDArray

from ytk.ui import words

Floats = NDArray[np.float64]

VERSION = 1
TRAIN, TEST, REPEAT = 66, 24, 6
FIRST = 20  # the opening block, read before the rest is answered
ASK = 5  # of the opening block, trials that ask for the reason in words
NEAR = 20  # both posts among each other's nearest, by subject and by words
APART = 200  # style model: neither among the other's nearest this many
SAME = 0.93  # full-width SigLIP cosine above which two posts are one upload
SUBJECTS = 60
PER_SUBJECT = 2  # pairs of one arm drawn from one subject
PER_MAKER = 2
HELD = 0.3  # share of the matched pairs whose subjects are kept for the test
# both and neither are a tie that also says how much the two are liked; same is an older tie
CHOICES = ("left", "right", "both", "neither", "same", "cant")
IMAGE = ("siglip2", "dinov3", "radio", "csd")
MEASURES = {
    "neutral": ("more gray, black and white", "more color"),
    "colors": ("a wider spread of colors", "a narrower spread of colors"),
    "vivid": ("more vivid color", "less vivid color"),
    "light": ("lighter", "darker"),
    "quiet": ("more flat, low-detail area", "less flat, low-detail area"),
    # added after his first reasons named editing; videos only
    "cuts": ("more cuts a minute", "fewer cuts a minute"),
    "motion": ("more movement within a shot", "less movement within a shot"),
}
CUT = 0.3  # ffmpeg scene score above which two frames are different shots


def _kmeans(x: Floats, k: int, tries: int, seed: int) -> tuple[NDArray[np.intp], Floats]:
    from sklearn.cluster import KMeans  # type: ignore[reportMissingTypeStubs]

    model = cast(Any, KMeans(k, n_init=cast(Any, tries), random_state=seed))
    with warnings.catch_warnings():
        # a flat picture has fewer colors than clusters asked for: that is the answer
        warnings.simplefilter("ignore")
        km: Any = model.fit(x)
    return np.asarray(km.labels_, dtype=np.intp), np.asarray(km.cluster_centers_, dtype=np.float64)


def _direction(x: Floats, y: NDArray[np.intp]) -> Floats:
    """The one direction a regularized fit finds between the two answers."""
    from sklearn.linear_model import LogisticRegression  # type: ignore[reportMissingTypeStubs]

    model = cast(Any, LogisticRegression(alpha=10.0, fit_intercept=False, max_iter=2000))
    fit: Any = model.fit(x, y)
    return np.asarray(fit.coef_[0], dtype=np.float64)


def _dir(root: Path) -> Path:
    d = root / "pairs"
    d.mkdir(parents=True, exist_ok=True)
    return d


def _kind(post: Path) -> str:
    if any(post.glob("video.*")):
        return "video"
    return "slides" if any(post.glob("slide-*.webp")) else ""


def draw(
    keys: Sequence[str],
    spaces: dict[str, Floats],
    full: Floats,
    by: Sequence[str | None],
    kind: Sequence[str],
    seed: int = 0,
    sizes: tuple[int, int, int] = (TRAIN, TEST, REPEAT),
) -> list[dict[str, Any]]:
    """The trials, in the order they are shown.

    Every pair is one subject (mutual neighbors by picture and by words, one subject cluster),
    one format, two creators, not one upload. Half of each split are drawn where the style
    model sees them far apart, half with no such gate. The test split shares no subject and
    no creator with the training split.
    """
    rng = random.Random(seed)
    n = len(keys)
    unit = {s: words._unit(spaces[s]) for s in ("siglip2", "text", "csd")}  # pyright: ignore[reportPrivateUsage]
    sim = {s: x @ x.T for s, x in unit.items()}
    for m in sim.values():
        np.fill_diagonal(m, -np.inf)
    rank = {s: np.argsort(np.argsort(-m, axis=1), axis=1) for s, m in sim.items()}
    subject, _ = _kmeans(
        np.hstack([unit["siglip2"], unit["text"]]), max(2, min(SUBJECTS, n // 8)), 3, seed
    )
    near = min(NEAR, max(2, n // 8))
    apart = min(APART, n // 10)
    mutual = np.ones((n, n), bool)
    for s in ("siglip2", "text"):
        mutual &= (rank[s] < near) & (near > rank[s].T)
    a, b = np.where(np.triu(mutual, 1))
    pool = [
        (i, j)
        for i, j in zip(a.tolist(), b.tolist(), strict=True)
        if subject[i] == subject[j]
        and kind[i]
        and kind[i] == kind[j]
        and by[i]
        and by[j]
        and by[i] != by[j]
        and full[i] @ full[j] < SAME
    ]
    rng.shuffle(pool)
    count = Counter(int(subject[i]) for i, _ in pool)
    held: set[int] = set()
    for s in rng.sample(sorted(count), len(count)):
        if sum(count[x] for x in held) >= HELD * len(pool):
            break
        held.add(s)

    used: set[int] = set()
    makers: Counter[str] = Counter()

    def take(split: str, arm: str, want: int, banned: set[str]) -> list[dict[str, Any]]:
        out: list[dict[str, Any]] = []
        per: Counter[int] = Counter()
        for i, j in pool:
            if len(out) == want:
                break
            s = int(subject[i])
            far = rank["csd"][i, j] >= apart and rank["csd"][j, i] >= apart
            if (
                (s in held) != (split == "test")
                or i in used
                or j in used
                or per[s] >= PER_SUBJECT
                or (arm == "apart" and not far)
                or {by[i], by[j]} & banned
                or max(makers[cast(str, by[i])], makers[cast(str, by[j])]) >= PER_MAKER
            ):
                continue
            used.update((i, j))
            per[s] += 1
            makers.update(cast(list[str], [by[i], by[j]]))
            left, right = (i, j) if rng.random() < 0.5 else (j, i)
            out.append(
                {
                    "left": keys[left],
                    "right": keys[right],
                    "arm": arm,
                    "split": split,
                    "subject": s,
                    "kind": kind[i],
                    "by": [by[left], by[right]],
                    "scores": {
                        **{m: round(float(sim[m][i, j]), 4) for m in sim},
                        "csd_rank": [int(rank["csd"][left, right]), int(rank["csd"][right, left])],
                    },
                }
            )
        return out

    n_train, n_test, n_repeat = sizes
    train = take("train", "apart", n_train // 2, set()) + take(
        "train", "control", n_train - n_train // 2, set()
    )
    taught = {cast(str, m) for t in train for m in t["by"]}
    test = take("test", "apart", n_test // 2, taught) + take(
        "test", "control", n_test - n_test // 2, taught
    )
    rng.shuffle(train)
    first = min(FIRST, len(train))
    rest = train[first:] + test
    rng.shuffle(rest)
    order = train[:first] + rest
    for t in order:
        t["repeat_of"] = None
        t["ask"] = False
    for t in rng.sample(order[:first], min(ASK, first)):
        t["ask"] = True
    # the same pair again late, sides swapped: how far his own answer repeats
    again = rng.sample(order[: len(order) // 3], min(n_repeat, len(order) // 3))
    for t in again:
        at = rng.randrange(2 * len(order) // 3, len(order) + 1)
        order.insert(
            at, {**t, "left": t["right"], "right": t["left"], "repeat_of": t, "ask": False}
        )
    for i, t in enumerate(order):
        t["id"] = f"t{i:03d}"
    for t in order:
        if t["repeat_of"] is not None:
            t["repeat_of"] = t["repeat_of"]["id"]
            t["by"] = t["by"][::-1]
            t["scores"] = {**t["scores"], "csd_rank": t["scores"]["csd_rank"][::-1]}
    return order


def queue(root: Path = words.CONTENT, seed: int = 0) -> dict[str, Any]:
    """The frozen queue; drawn and written the first time it is asked for."""
    f = _dir(root) / "queue.json"
    if f.is_file():
        return cast(dict[str, Any], json.loads(f.read_text()))
    v = words.views(root, wait=True)
    if v is None:
        raise RuntimeError("no views to draw pairs from")
    by = words.creators(root)
    trials = draw(
        v.keys,
        v.spaces,
        v.siglip,
        [by.get(k) for k in v.keys],
        [_kind(root / k) for k in v.keys],
        seed,
    )
    q = {
        "id": uuid.uuid4().hex[:12],
        "version": VERSION,
        "seed": seed,
        "built": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "features": {"posts": len(v.keys), "dims": words.DIMS, "spaces": list(v.spaces)},
        "rule": {"near": NEAR, "apart": APART, "same": SAME, "subjects": SUBJECTS},
        "trials": trials,
    }
    tmp = f.with_suffix(".tmp")
    tmp.write_text(json.dumps(q, indent=1))
    tmp.rename(f)
    return q


def _log(root: Path) -> list[dict[str, Any]]:
    f = _dir(root) / "answers.jsonl"
    if not f.is_file():
        return []
    return [json.loads(line) for line in f.read_text().splitlines() if line.strip()]


def standing(root: Path = words.CONTENT) -> dict[str, dict[str, Any]]:
    """Each trial's answer as it stands: the last line written for it, unless that undid it."""
    last: dict[str, dict[str, Any]] = {}
    drawn = queue(root)["id"]
    for row in _log(root):
        # answers given to an earlier drawing of the queue are about other pairs
        if row.get("queue") != drawn:
            continue
        if row["choice"] == "undone":
            last.pop(row["trial"], None)
        else:
            last[row["trial"]] = row
    return last


def state(root: Path = words.CONTENT) -> dict[str, Any]:
    """Where the sitting is: the next pair to show, with nothing about how it was drawn."""
    trials = queue(root)["trials"]
    done = standing(root)
    todo = [t for t in trials if t["id"] not in done]
    nxt = todo[0] if todo else None
    n = len(trials) - len(todo)
    first = [done[t["id"]] for t in trials[:FIRST] if t["id"] in done]
    return {
        "queue": queue(root)["id"],
        "total": len(trials),
        "done": n,
        "next": nxt and {k: nxt[k] for k in ("id", "left", "right", "ask")},
        "first": FIRST,
        "first_cant": sum(r["choice"] == "cant" for r in first),
        "complete": nxt is None,
    }


def answer(body: dict[str, Any], root: Path = words.CONTENT) -> dict[str, Any]:
    """Append one answer (or an undo of the last one) and return the new state."""
    trials = {t["id"]: t for t in queue(root)["trials"]}
    done = standing(root)
    choice = str(body.get("choice") or "")
    if choice == "undone":
        if not done:
            return state(root)
        trial = max(done.values(), key=lambda r: r["seq"])["trial"]
    else:
        trial = str(body.get("trial") or "")
        if trial not in trials or choice not in CHOICES:
            raise ValueError("unknown trial or choice")
        # only the pair on screen can be answered: a late or repeated send is dropped
        showing = cast(dict[str, Any], state(root)["next"] or {})
        if trial != showing.get("id") or body.get("queue") != queue(root)["id"]:
            raise ValueError("that pair is not the one being shown")
    t = trials[trial]
    row: dict[str, Any] = {
        "queue": queue(root)["id"],
        "trial": trial,
        "seq": len(_log(root)),
        "choice": choice,
        "left": t["left"],
        "right": t["right"],
        "ms": int(body.get("ms") or 0),
        "reason": str(body.get("reason") or "").strip()[:400],
        "shown": body.get("shown") or {},
        "session": str(body.get("session") or "")[:40],
        "revises": trial in done,
        "at": time.strftime("%Y-%m-%dT%H:%M:%S"),
    }
    with (_dir(root) / "answers.jsonl").open("a") as f:
        f.write(json.dumps(row) + "\n")
    return state(root)


def _lab(rgb: Floats) -> Floats:
    """sRGB in 0..1 to CIE L*a*b* (D65)."""
    lin = np.where(rgb > 0.04045, ((rgb + 0.055) / 1.055) ** 2.4, rgb / 12.92)
    m = np.array([[0.4124, 0.3576, 0.1805], [0.2126, 0.7152, 0.0722], [0.0193, 0.1192, 0.9505]])
    xyz = lin @ m.T / np.array([0.9505, 1.0, 1.089])
    f: Floats = np.where(xyz > 0.008856, np.cbrt(xyz), 7.787 * xyz + 16 / 116)
    lab: Floats = np.empty(rgb.shape)
    lab[..., 0] = 116 * f[..., 1] - 16
    lab[..., 1] = 500 * (f[..., 0] - f[..., 1])
    lab[..., 2] = 200 * (f[..., 1] - f[..., 2])
    return lab


def _trim(rgb: Floats) -> Floats:
    """Cut flat bars off the edges (letterboxing), at most a quarter from each side."""
    lum = rgb.mean(2)
    rows, cols = lum.std(1) > 0.02, lum.std(0) > 0.02
    h, w = lum.shape

    def span(live: NDArray[np.bool_], size: int) -> tuple[int, int]:
        on = np.flatnonzero(live)
        if len(on) == 0:
            return 0, size
        return min(int(on[0]), size // 4), max(int(on[-1]) + 1, size - size // 4)

    (t, b), (lft, r) = span(rows, h), span(cols, w)
    return rgb[t:b, lft:r]


def _frames(post: Path, most: int = 6) -> list[Floats]:
    from PIL import Image

    files = [p for p in words._images(post) if not p.name.startswith("._")]  # pyright: ignore[reportPrivateUsage]
    step = max(1, math.ceil(len(files) / most))
    out: list[Floats] = []
    for p in files[::step][:most]:
        with Image.open(p) as im:
            im = im.convert("RGB")
            im.thumbnail((160, 160))
            out.append(_trim(np.asarray(im, dtype=np.float64) / 255))
    return out


def _ffmpeg() -> str:
    # the hub runs under launchd's bare PATH
    return shutil.which("ffmpeg") or "/opt/homebrew/bin/ffmpeg"


def moving(post: Path) -> tuple[float, float] | None:
    """Cuts a minute and the usual frame-to-frame change inside a shot; None with no video."""
    video = next(iter(sorted(post.glob("video.*"))), None)
    if video is None:
        return None
    out = subprocess.run(
        [_ffmpeg(), "-v", "error", "-threads", "1", "-i", str(video), "-an"]
        + ["-vf", "fps=6,scale=96:-2,select='gte(scene,0)',metadata=print:file=-"]
        + ["-f", "null", "-"],
        capture_output=True,
        text=True,
        check=False,
    ).stdout
    score = np.array([float(x) for x in re.findall(r"scene_score=([0-9.]+)", out)][1:])
    if len(score) < 6:
        return None
    cuts = score > CUT
    within = score[~cuts]
    return (
        round(float(cuts.sum() / (len(score) / 6 / 60)), 2),
        round(float(np.median(within)) if len(within) else 0.0, 5),
    )


def describe(post: Path) -> dict[str, Any] | None:
    """Palette and quiet area for one post, measured on its frames with the bars cut off.

    `swatches` are up to six colors with the share of the picture each covers; `quiet` is the
    share of the picture, in small blocks, that holds almost no detail.
    """
    frames = _frames(post)
    if not frames:
        return None
    px = np.concatenate([f.reshape(-1, 3) for f in frames])
    px = px[np.random.default_rng(0).choice(len(px), min(len(px), 8000), replace=False)]
    lab = _lab(px)
    chroma = np.hypot(lab[:, 1], lab[:, 2])
    labels, centers = _kmeans(lab, 6, 2, 0)
    share = np.bincount(labels, minlength=6) / len(lab)
    # two clusters a viewer would call one color count as one
    groups: list[list[int]] = []
    for c in np.argsort(-share).tolist():
        for g in groups:
            if np.linalg.norm(centers[c] - centers[g[0]]) < 14:
                g.append(c)
                break
        else:
            groups.append([c])
    swatches: list[dict[str, Any]] = []
    for g in groups:
        rgb = px[np.isin(labels, g)].mean(0)
        hexed = "#" + "".join(f"{round(float(x) * 255):02x}" for x in rgb)
        swatches.append({"hex": hexed, "share": round(float(share[g].sum()), 3)})
    swatches.sort(key=lambda s: -s["share"])
    p = np.array([s["share"] for s in swatches])
    quiet: list[float] = []
    for f in frames:
        lum = f @ np.array([0.299, 0.587, 0.114])
        gy, gx = np.gradient(lum)
        g = np.hypot(gx, gy)
        h, w = (g.shape[0] // 8) * 8, (g.shape[1] // 8) * 8
        if h == 0 or w == 0:
            continue
        blocks = g[:h, :w].reshape(h // 8, 8, w // 8, 8).mean((1, 3))
        quiet.append(float((blocks < 0.012).mean()))
    moves = moving(post)
    return {
        "cuts": moves and moves[0],
        "motion": moves and moves[1],
        "swatches": swatches,
        "neutral": round(float((chroma < 10).mean()), 3),
        "colors": round(float(np.exp(-(p * np.log(p.clip(1e-9))).sum())), 3),
        "vivid": round(float((chroma > 45).mean()), 3),
        "light": round(float(lab[:, 0].mean() / 100), 3),
        "quiet": round(float(np.mean(quiet)) if quiet else 0.0, 3),
    }


def described(root: Path = words.CONTENT) -> dict[str, dict[str, Any]]:
    """`describe` for every post in the queue, kept beside it."""
    f = _dir(root) / "described.json"
    have: dict[str, dict[str, Any]] = json.loads(f.read_text()) if f.is_file() else {}
    want = {k for t in queue(root)["trials"] for k in (t["left"], t["right"])}
    new = False
    for k in sorted(want - set(have)):
        d = describe(root / k)
        if d is not None:
            have[k] = d
            new = True
    if new:
        f.write_text(json.dumps(have))
    return have


def _binom(k: int, n: int) -> float:
    """Two-sided chance of a split at least this uneven from a fair coin."""
    if n == 0:
        return 1.0
    tail = sum(math.comb(n, i) for i in range(min(k, n - k) + 1)) / 2**n
    return min(1.0, 2 * tail)


def readout(root: Path = words.CONTENT) -> dict[str, Any]:
    """What the answers say, read once the sitting is over.

    Tallies count only pairs he chose between, first showings only. The model line is one
    fit, declared before any answer: the four image models' differences, trained on the
    training split and scored on the pairs whose subjects and creators it never saw.
    """
    trials = queue(root)["trials"]
    done = standing(root)
    rows = [(t, done[t["id"]]) for t in trials if t["id"] in done]
    chose = [(t, r) for t, r in rows if r["choice"] in ("left", "right")]
    firsts = [(t, r) for t, r in chose if t["repeat_of"] is None]
    repeats = [
        (done[t["repeat_of"]]["choice"], r["choice"])
        for t, r in rows
        if t["repeat_of"] is not None and t["repeat_of"] in done
    ]
    flip = {"left": "right", "right": "left"}
    desc = described(root)
    spread = {
        m: float(np.std([d[m] for d in desc.values() if d.get(m) is not None] or [0.0]))
        for m in MEASURES
    }

    def tally(m: str, picked: list[tuple[dict[str, Any], dict[str, Any]]]) -> dict[str, Any]:
        more = n = 0
        subjects: Counter[int] = Counter()
        for t, r in picked:
            win, lose = (
                (t["left"], t["right"]) if r["choice"] == "left" else (t["right"], t["left"])
            )
            if desc.get(win, {}).get(m) is None or desc.get(lose, {}).get(m) is None:
                continue
            gap = desc[win][m] - desc[lose][m]
            # a pair speaks for a measure only where the two posts clearly differ on it
            if gap == 0 or abs(gap) < 0.5 * spread[m]:
                continue
            n += 1
            more += gap > 0
            subjects[t["subject"]] += 1 if gap > 0 else -1
        return {
            "more": more,
            "of": n,
            "p": round(_binom(more, n), 4),
            "subjects_more": sum(x > 0 for x in subjects.values()),
            "subjects_less": sum(x < 0 for x in subjects.values()),
        }

    measures = [
        {
            "measure": m,
            "more_label": MEASURES[m][0],
            "less_label": MEASURES[m][1],
            "all": tally(m, firsts),
            "apart": tally(m, [x for x in firsts if x[0]["arm"] == "apart"]),
            "control": tally(m, [x for x in firsts if x[0]["arm"] == "control"]),
        }
        for m in MEASURES
    ]

    model: dict[str, Any] = {"ready": False}
    v = words.views(root)
    if v is not None:
        at = v.index()
        x = np.hstack([v.spaces[s] for s in IMAGE])

        def diffs(split: str) -> tuple[Floats, NDArray[np.intp]]:
            use = [
                (t, r)
                for t, r in firsts
                if t["split"] == split and t["left"] in at and t["right"] in at
            ]
            d = np.array([x[at[t["left"]]] - x[at[t["right"]]] for t, _ in use]).reshape(
                len(use), x.shape[1]
            )
            return d, np.array([int(r["choice"] == "left") for _, r in use], dtype=np.intp)

        (dtr, ytr), (dte, yte) = diffs("train"), diffs("test")
        if len(ytr) >= 20 and len(yte) >= 8:
            # each pair also counts mirrored, so the fit cannot learn a side
            way = _direction(np.vstack([dtr, -dtr]), np.r_[ytr, 1 - ytr])
            wins = int(((dte @ way > 0) == (yte == 1)).sum())
            model = {
                "ready": True,
                "trained_on": len(ytr),
                "held": sum(t["split"] == "test" and t["repeat_of"] is None for t in trials),
                "wins": wins,
                "of": len(yte),
                "p": round(_binom(wins, len(yte)), 4),
            }

    return {
        "complete": state(root)["complete"],
        "answered": len(rows),
        "choices": dict(Counter(r["choice"] for _, r in rows)),
        "left_share": round(sum(r["choice"] == "left" for _, r in chose) / max(len(chose), 1), 3),
        "repeats": {
            # a tie given twice is the same answer; a side is the same when it swapped with the sides
            "same": sum(a == flip.get(b, b) for a, b in repeats),
            "of": len(repeats),
        },
        "subjects": len({t["subject"] for t, _ in firsts}),
        "measures": measures,
        "model": model,
        "reasons": [
            {
                "trial": t["id"],
                "left": t["left"],
                "right": t["right"],
                "choice": r["choice"],
                "reason": r["reason"],
            }
            for t, r in rows
            if r["reason"]
        ],
        "pairs": [
            {
                "trial": t["id"],
                "left": t["left"],
                "right": t["right"],
                "choice": r["choice"],
                "arm": t["arm"],
                "split": t["split"],
                "repeat": t["repeat_of"] is not None,
            }
            for t, r in rows
        ],
        "described": desc,
    }


# --- pairs for one word: which of two is more of it --------------------------

_read: dict[str, dict[str, Any]] = {}
_learning: dict[str, threading.Thread] = {}
UNSURE = 200  # the posts the word's model is least sure of; pairs are drawn among them
LIKE = 5  # the second post is one of this many nearest the first in subject


def word_pair(slug: str, root: Path = words.CONTENT, seed: int | None = None) -> dict[str, Any]:
    """Two posts the word's model cannot place, alike in subject: which is more of the word.

    Posts with a yes or a firm no, and posts already compared for this word, are left out.
    Nothing about the model's reading goes with the pair.
    """
    # while a verdict is being learned the last reading still draws the pairs: a refit takes
    # seconds and the page must not wait on it
    learning = _learning.get(slug)
    w = (
        _read[slug]
        if learning and learning.is_alive() and slug in _read
        else words.scores(slug, root)
    )
    _read[slug] = w
    v = words.views(root)
    done = [r for r in _word_log(slug, root) if r["choice"] != "cant"]
    # a verdict is in the log before it is in the reading the pair is drawn from
    judged = {
        k for r in done if r["choice"] in ("both", "neither") for k in (r["left"], r["right"])
    }
    out: dict[str, Any] = {"name": w["name"], "answered": len(done), "left": None, "right": None}
    if v is None or not w["p"]:
        return out
    rng = random.Random(seed)
    by = words.creators(root)
    taken = {*w["yes"], *w["no"], *judged} | {k for r in done for k in (r["left"], r["right"])}
    at = v.index()
    unsure = sorted(
        (k for k in w["p"] if k not in taken and k in at and by.get(k) and _kind(root / k)),
        key=lambda k: abs(w["p"][k] - 0.5),
    )[:UNSURE]
    if len(unsure) < 2:
        return out
    first = rng.choice(unsure[: UNSURE // 2])
    x = words._unit(v.spaces["siglip2"])  # pyright: ignore[reportPrivateUsage]
    others = [
        k
        for k in unsure
        if k != first and by[k] != by[first] and _kind(root / k) == _kind(root / first)
    ]
    if not others:
        return out
    near = np.argsort(-(x[[at[k] for k in others]] @ x[at[first]]))[:LIKE]
    pair = [first, others[int(rng.choice(near.tolist()))]]
    rng.shuffle(pair)
    return {**out, "left": pair[0], "right": pair[1]}


def _word_log(slug: str, root: Path) -> list[dict[str, Any]]:
    f = words._dir(root) / f"{slug}.pairs.jsonl"  # pyright: ignore[reportPrivateUsage]
    if not f.is_file():
        return []
    return [json.loads(line) for line in f.read_text().splitlines() if line.strip()]


def word_answer(slug: str, body: dict[str, Any], root: Path = words.CONTENT) -> dict[str, Any]:
    """Log one comparison for a word and return the next pair.

    Both and neither are verdicts on each post and go into the word's answers at once. A
    choice says only which has more of it, so it is kept in the log and changes no answer.
    """
    words.load_word(slug, root)
    left, right, choice = (str(body.get(k) or "") for k in ("left", "right", "choice"))
    if choice not in ("left", "right", "both", "neither", "cant"):
        raise ValueError("unknown choice")
    if not all(re.fullmatch(r"[0-9a-f]{12}", k) for k in (left, right)) or left == right:
        raise ValueError("a comparison needs two posts")
    row: dict[str, Any] = {
        "left": left,
        "right": right,
        "choice": choice,
        "ms": int(body.get("ms") or 0),
        "reason": str(body.get("reason") or "").strip()[:400],
        "shown": body.get("shown") or {},
        "session": str(body.get("session") or "")[:40],
        "at": time.strftime("%Y-%m-%dT%H:%M:%S"),
    }
    with (words._dir(root) / f"{slug}.pairs.jsonl").open("a") as f:  # pyright: ignore[reportPrivateUsage]
        f.write(json.dumps(row) + "\n")
    verdict = {"both": "yes", "neither": "no"}.get(choice)
    if verdict:
        nxt = word_pair(slug, root)
        for k in (left, right):
            words.judge(slug, k, verdict, root)
        _learning[slug] = threading.Thread(target=words.scores, args=(slug, root), daemon=True)
        _learning[slug].start()
        return nxt
    return word_pair(slug, root)

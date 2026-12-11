"""Questions with substance, asked on /pairs: is this a group, does this belong, what do you notice.

One screen is drawn at a time and kept until it is answered, so a reload shows the same
screen. Every answer is a line in an append-only log. Naming a group makes a word whose
yes posts are the ones kept and whose firm noes are the ones struck; the screens that
follow ask whether more posts belong to it, and the word's guess for each post is written
down before the answer, so those screens also test the word on posts it has not seen.
"""

from __future__ import annotations

import json
import random
import time
import uuid
from pathlib import Path
from typing import Any, cast

import numpy as np
from numpy.typing import NDArray

from ytk.ui import words

Floats = NDArray[np.float64]

KINDS = ("group", "belong", "notice", "odd")
EYES = ("siglip2", "dinov3", "radio", "csd")  # the look; speech and captions stay out
GROUPS = 60  # clusters of the archive by look
SHOW = 9  # posts on a group or belong screen: one number key each
UNCOVERED = 0.7  # share of a cluster no word claims before it is asked about
BELONG = 4  # belong screens after a group is named, before other questions return
NOTICE_EVERY = 3  # every third screen asks what you notice about one post
ODD_EVERY = 5  # every fifth asks which of three does not belong
ODD_FROM = 6  # yes posts a word needs before its odd-one-out is asked


def _dir(root: Path) -> Path:
    d = root / "questions"
    d.mkdir(parents=True, exist_ok=True)
    return d


def log(root: Path = words.CONTENT) -> list[dict[str, Any]]:
    f = _dir(root) / "log.jsonl"
    if not f.is_file():
        return []
    return [json.loads(line) for line in f.read_text().splitlines() if line.strip()]


def _look(v: words.Views) -> Floats:
    """One unit vector per post: the four image models side by side, each weighed alike."""
    x = np.hstack([words._unit(v.spaces[s]) for s in EYES])  # pyright: ignore[reportPrivateUsage]
    return words._unit(x)  # pyright: ignore[reportPrivateUsage]


_clusters: tuple[int, NDArray[np.intp], Floats] | None = None


def _groups(v: words.Views) -> tuple[NDArray[np.intp], Floats]:
    global _clusters
    if _clusters is not None and _clusters[0] == id(v):
        return _clusters[1], _clusters[2]
    from ytk.ui.pairs import _kmeans  # pyright: ignore[reportPrivateUsage]

    x = _look(v)
    labels, centers = _kmeans(x, max(2, min(GROUPS, len(v.keys) // 12)), 3, 0)
    _clusters = (id(v), labels, centers)
    return labels, centers


def _claimed(root: Path) -> set[str]:
    return {k for d in words.list_words(root) for k in words.load_word(d["slug"], root)["yes"]}


def _spread_out(
    order: list[str], by: dict[str, str], want: int, avoid: set[str] | frozenset[str] = frozenset()
) -> list[str]:
    """The first `want` of `order`, at most one per creator, skipping `avoid`."""
    out: list[str] = []
    makers: set[str] = set()
    for k in order:
        m = by.get(k, k)
        if k in avoid or m in makers:
            continue
        out.append(k)
        makers.add(m)
        if len(out) == want:
            break
    return out


def _draw_group(v: words.Views, root: Path, rows: list[dict[str, Any]], rng: random.Random):
    labels, centers = _groups(v)
    x = _look(v)
    claimed = _claimed(root)
    asked = {r["cluster"] for r in rows if r["kind"] == "group"}
    shown = {k for r in rows for k in r.get("posts", [])}
    by = words.creators(root)
    open_: list[int] = []
    for c in range(len(centers)):
        members = np.flatnonzero(labels == c)
        if c in asked or len(members) < SHOW:
            continue
        free = sum(v.keys[i] not in claimed for i in members) / len(members)
        if free >= UNCOVERED:
            open_.append(c)
    if not open_:
        return None
    c = rng.choice(open_)
    members = np.flatnonzero(labels == c)
    near = members[np.argsort(-(x[members] @ centers[c]))]
    posts = _spread_out([v.keys[i] for i in near], by, SHOW, claimed | shown)
    if len(posts) < SHOW // 2:
        return None
    rng.shuffle(posts)
    return {"kind": "group", "cluster": int(c), "posts": posts}


def _guess(v: words.Views, word: dict[str, Any], keys: list[str]) -> dict[str, float]:
    """How much each post is the word, as the word sees it before the answer.

    A fitted word gives its probability; before it has learned, the guess is how much
    nearer the post is to the posts kept than to the posts struck.
    """
    at = v.index()
    if word["p"]:
        return {k: float(word["p"][k]) for k in keys if k in word["p"]}
    x = _look(v)
    yes = [at[k] for k in word["yes"] if k in at]
    no = [at[k] for k in word["no"] if k in at]
    if not yes:
        return {}
    s = x @ x[yes].mean(0) - (x @ x[no].mean(0) if no else 0)
    rank = np.argsort(np.argsort(s)) / max(len(s) - 1, 1)
    return {k: round(float(rank[at[k]]), 4) for k in keys if k in at}


def _draw_belong(v: words.Views, root: Path, slug: str, rng: random.Random):
    w = words.scores(slug, root)
    done = {*w["yes"], *w["seen"], *w["no"]}
    by = words.creators(root)
    every = [k for k in v.keys if k not in done]
    guess = _guess(v, w, every)
    if not guess:
        return None
    if w["p"]:
        order = sorted(guess, key=lambda k: abs(guess[k] - 0.5))
        posts = _spread_out(order, by, SHOW)
    else:
        # before it learns: mostly the nearest, a third from further out, so a no can show up
        order = sorted(guess, key=lambda k: -guess[k])
        near = _spread_out(order[: SHOW * 6], by, SHOW - SHOW // 3)
        edge = _spread_out(order[SHOW * 6 : SHOW * 20], by, SHOW // 3, set(near))
        posts = near + edge
    if not posts:
        return None
    rng.shuffle(posts)
    return {
        "kind": "belong",
        "word": slug,
        "name": w["name"],
        "posts": posts,
        "guess": {k: guess[k] for k in posts},
        "learned": bool(w["p"]),
    }


def _draw_notice(v: words.Views, root: Path, rows: list[dict[str, Any]], rng: random.Random):
    seen = {k for r in rows if r["kind"] == "notice" for k in r["posts"]}
    claimed = sorted(_claimed(root) - seen)
    pool = claimed or [k for k in v.keys if k not in seen]
    return {"kind": "notice", "posts": [rng.choice(pool)]} if pool else None


def _draw_odd(v: words.Views, root: Path, rows: list[dict[str, Any]], rng: random.Random):
    """Three yes posts of one word, as far apart in look as its yes posts go."""
    x = _look(v)
    at = v.index()
    asked = {k for r in rows if r["kind"] == "odd" for k in r["posts"]}
    ready = [
        d["slug"]
        for d in words.list_words(root)
        if len([k for k in words.load_word(d["slug"], root)["yes"] if k in at]) >= ODD_FROM
    ]
    if not ready:
        return None
    slug = rng.choice(ready)
    yes = [k for k in words.load_word(slug, root)["yes"] if k in at and k not in asked]
    if len(yes) < 3:
        return None
    first = rng.choice(yes)
    pick = [first]
    while len(pick) < 3:
        rest = [k for k in yes if k not in pick]
        near = np.max(np.array([[x[at[k]] @ x[at[p]] for p in pick] for k in rest]), axis=1)
        pick.append(rest[int(np.argmin(near))])
    rng.shuffle(pick)
    return {"kind": "odd", "word": slug, "name": words.load_word(slug, root)["name"], "posts": pick}


def _draw(root: Path) -> dict[str, Any] | None:
    v = words.views(root)
    if v is None:
        return None
    rows = log(root)
    answered = [r for r in rows if r.get("answer") is not None]
    n = len(answered)
    rng = random.Random(n)
    named = [r for r in answered if r["kind"] == "group" and r["answer"].get("word")]
    screen = None
    if named:
        last = named[-1]
        after = [r for r in answered[answered.index(last) + 1 :] if r["kind"] == "belong"]
        if len(after) < BELONG:
            screen = _draw_belong(v, root, last["answer"]["word"], rng)
    if screen is None and n and n % NOTICE_EVERY == NOTICE_EVERY - 1:
        screen = _draw_notice(v, root, rows, rng)
    if screen is None and n and n % ODD_EVERY == ODD_EVERY - 1:
        screen = _draw_odd(v, root, rows, rng)
    if screen is None:
        screen = _draw_group(v, root, rows, rng)
    if screen is None:
        return None
    return {"id": uuid.uuid4().hex[:10], "drawn": time.strftime("%Y-%m-%dT%H:%M:%S"), **screen}


def current(root: Path = words.CONTENT) -> dict[str, Any]:
    """The screen on show: the one drawn and not yet answered, or a new one."""
    f = _dir(root) / "current.json"
    if f.is_file():
        return cast(dict[str, Any], json.loads(f.read_text()))
    screen = _draw(root)
    if screen is None:
        return {"id": None, "kind": None, "posts": []}
    tmp = f.with_suffix(".tmp")
    tmp.write_text(json.dumps(screen))
    tmp.replace(f)
    return screen


def answer(body: dict[str, Any], root: Path = words.CONTENT) -> dict[str, Any]:
    """Write the answer to the screen on show, apply it to the words, and draw the next."""
    screen = current(root)
    if not screen.get("id") or body.get("id") != screen["id"]:
        raise ValueError("that screen is not the one being shown")
    posts: list[str] = screen["posts"]
    got: dict[str, Any] = {"skipped": bool(body.get("skip"))}
    if not got["skipped"]:
        kind = screen["kind"]
        if kind in ("group", "belong"):
            struck = [k for k in cast(list[Any], body.get("struck") or []) if k in posts]
            got["struck"] = struck
            kept = [k for k in posts if k not in struck]
            slug = screen.get("word")
            if kind == "group":
                name = str(body.get("name") or "").strip()[:60]
                got["name"] = name
                got["not_a_thing"] = bool(body.get("not_a_thing")) and not name
                if name and words.slug(name):
                    # a name already in use adds to that word: the same words mean the same thing
                    slug = words.create_word(name, root, seed=kept)
            if slug and (kind == "belong" or got.get("name")):
                got["word"] = slug
                for k in kept:
                    words.judge(slug, k, "yes", root)
                for k in struck:
                    words.judge(slug, k, "no", root)
        elif kind == "notice":
            got["text"] = str(body.get("text") or "").strip()[:600]
        elif kind == "odd":
            odd = body.get("odd")
            if odd not in posts:
                raise ValueError("the odd one must be one of the three")
            got["odd"] = odd
            got["text"] = str(body.get("text") or "").strip()[:600]
    row = {
        **screen,
        "answer": got,
        "ms": int(body.get("ms") or 0),
        "session": str(body.get("session") or "")[:40],
        "at": time.strftime("%Y-%m-%dT%H:%M:%S"),
    }
    with (_dir(root) / "log.jsonl").open("a") as f:
        f.write(json.dumps(row) + "\n")
    (_dir(root) / "current.json").unlink(missing_ok=True)
    return current(root)

"""Themes in the content pass: cluster every post's content vector, show what each group holds.

    uv run python scripts/content_themes.py [--k 24] [--show 4] [--out ~/.ytk/content/themes.json]
    uv run python scripts/content_themes.py --within 1 --k 8    # split one group of that run

Reads ~/.ytk/content/<key>/vectors.npz (speech + frames + on-screen text, caption last).
Vectors are mean-centered before cosine: the shared "short social video" direction
otherwise dominates every similarity. Average linkage, cut at k groups.
"""

from __future__ import annotations

import argparse
import json
import re
from collections import Counter
from pathlib import Path
from typing import Any, cast

import numpy as np
from numpy.typing import NDArray
from scipy.cluster import hierarchy  # pyright: ignore[reportMissingTypeStubs]
from scipy.spatial.distance import pdist

CONTENT = Path.home() / ".ytk" / "content"
WORD = re.compile(r"[a-z][a-z0-9+#.-]{2,}")
STOP = {
    "the",
    "and",
    "for",
    "with",
    "this",
    "that",
    "from",
    "are",
    "was",
    "were",
    "but",
    "not",
    "you",
    "your",
    "have",
    "has",
    "had",
    "its",
    "into",
    "about",
    "over",
    "then",
    "than",
    "they",
    "them",
    "their",
    "there",
    "what",
    "which",
    "while",
    "when",
    "where",
    "who",
    "will",
    "would",
    "can",
    "could",
    "should",
    "frame",
    "frames",
    "video",
    "shows",
    "shown",
    "showing",
    "show",
    "text",
    "screen",
    "person",
    "man",
    "woman",
    "appears",
    "visible",
    "background",
    "one",
    "two",
    "some",
    "more",
    "other",
    "also",
    "each",
    "image",
    "displayed",
    "scene",
    "speech",
    "caption",
    "summary",
    "like",
    "just",
    "very",
    "overlaid",
    "white",
    "black",
    "large",
    "small",
    "top",
    "bottom",
    "left",
    "right",
    "center",
    "close-up",
    "view",
    "wearing",
}


# Names for the k=24 run, read off its frame sheets (section 73); sizes guard against a rerun.
SHELVES = [
    (587, "3D and visual tools"),
    (474, "AI and code"),
    (338, "Relationship skits"),
    (277, "Boxing and fighting"),
    (265, "Cooking, meal prep"),
    (203, "Books, film, anime"),
    (187, "Self-help talks"),
    (169, "Hardware builds"),
    (149, "Math and ML explainers"),
    (117, "New York City"),
    (104, "Shopping, gift lists"),
    (96, "Music, DJ sets"),
    (93, "Interiors"),
    (87, "Science, the brain"),
    (85, "Games"),
    (75, "Caption only"),
    (72, "Trading"),
    (51, "Maps, surveying"),
    (30, "Free archives"),
    (28, "Cars"),
    (25, "Cardistry"),
    (19, "CS student life"),
    (11, "Type, shorthand"),
    (3, "Color palettes"),
]


def load() -> tuple[list[Path], NDArray[np.float64]]:
    dirs = sorted(p.parent for p in CONTENT.glob("*/vectors.npz"))
    vecs = np.stack([np.load(d / "vectors.npz")["content"] for d in dirs]).astype(np.float64)
    return dirs, vecs


def label(d: Path) -> str:
    """How the hub shows a post: its author and the start of its caption."""
    f = d / "read.json"
    r = cast(dict[str, Any], json.loads(f.read_text())) if f.exists() else {}
    cap = " ".join((r.get("caption") or "").split())[:70] or "(no caption)"
    return f"@{r.get('author') or '?'}: {cap}"


def summary(d: Path) -> str:
    f = d / "frames.json"
    s = json.loads(f.read_text()).get("summary", "") if f.exists() else ""
    return " ".join(str(s).split())[:220]


def words(d: Path) -> Counter[str]:
    t = (d / "content.txt").read_text().lower() if (d / "content.txt").exists() else ""
    t = t.split("\ncaption:")[0]
    return Counter(w for w in set(WORD.findall(t)) if w not in STOP)


def _media(d: Path) -> dict[str, Any]:
    video = next((p.name for p in sorted(d.glob("video.*")) if p.suffix != ".json"), None)
    slides = len(list(d.glob("slide-*.webp")))
    frames = len(list((d / "frames").glob("f-*.jpg"))) if (d / "frames").is_dir() else 0
    return {"video": video, "slides": slides, "frames": frames}


def _terms(
    idx: list[int], docs: list[Counter[str]], df: Counter[str], n: int, top: int
) -> list[str]:
    tf: Counter[str] = Counter()
    for i in idx:
        tf.update(docs[i])
    ranked = sorted(
        (w for w in tf if tf[w] >= max(3, len(idx) // 8)),
        key=lambda w: -(tf[w] / len(idx)) * np.log(n / df[w]),
    )
    # "api." and "apis" are the same word as "api" for a reader; keep the first form seen.
    seen: set[str] = set()
    out: list[str] = []
    for w in ranked:
        stem = w.strip(".-").removesuffix("s")
        if stem and stem not in seen:
            seen.add(stem)
            out.append(w.strip(".-"))
    return out[:top]


def pieces(target: int, out: Path) -> None:
    """Cut every shelf of themes.json into small pieces and score how disputed each is.

    A post is disputed when its vector sits closer to another shelf's center than to
    its own; a piece's score is the share of its posts that are.
    """
    groups = json.loads((CONTENT / "themes.json").read_text())["groups"]
    assert [g["size"] for g in groups] == [s for s, _ in SHELVES], "rerun --k 24 first"
    dirs, x = load()
    x = x - x.mean(0)
    x /= np.linalg.norm(x, axis=1, keepdims=True)
    at = {d.name: i for i, d in enumerate(dirs)}
    members = [[at[k] for k in g["keys"]] for g in groups]
    cen = np.stack([x[m].mean(0) for m in members])
    cen /= np.linalg.norm(cen, axis=1, keepdims=True)
    sims = x @ cen.T
    docs = [words(d) for d in dirs]
    df: Counter[str] = Counter()
    for c in docs:
        df.update(c)
    shelves: list[dict[str, Any]] = []
    for s, m in enumerate(members):
        sub = x[m] - x[m].mean(0)
        sub /= np.linalg.norm(sub, axis=1, keepdims=True) + 1e-9
        k = max(1, round(len(m) / target)) if len(m) > 40 else 1
        if k > 1:
            # Ward keeps pieces even-sized; average linkage leaves a few giants and many singletons.
            z = cast(NDArray[np.float64], hierarchy.linkage(sub, "ward"))  # pyright: ignore[reportUnknownMemberType]
            lab = cast(NDArray[np.int32], hierarchy.fcluster(z, k, "maxclust"))  # pyright: ignore[reportUnknownMemberType]
        else:
            lab = np.ones(len(m), dtype=np.int32)
        parts: list[list[int]] = [
            np.flatnonzero(lab == g).tolist() for g in sorted(set(lab.tolist()))
        ]
        big = [p for p in parts if len(p) >= 6] or parts
        for p in (p for p in parts if p not in big):
            cs = [sub[q].mean(0) for q in big]
            for j in p:
                big[int(np.argmax([float(sub[j] @ c) for c in cs]))].append(j)
        out_pieces: list[dict[str, Any]] = []
        for p in big:
            idx = [m[j] for j in p]
            pc = x[idx].mean(0)
            idx.sort(key=lambda i: -float(x[i] @ pc))
            own = sims[idx, s]
            other = sims[idx].copy()
            other[:, s] = -np.inf
            alt = other.argmax(1)
            disputed = other.max(1) > own
            leans = Counter(int(a) for a, dsp in zip(alt, disputed, strict=True) if dsp)
            terms = _terms(idx, docs, df, len(dirs), 6)
            out_pieces.append(
                {
                    "id": f"{s + 1}.{len(out_pieces) + 1}",
                    "name": ", ".join(terms[:3]) or "(no shared words)",
                    "terms": terms,
                    "size": len(idx),
                    "disputed": round(float(disputed.mean()), 3),
                    "leans": [
                        {"shelf": SHELVES[a][1], "posts": c} for a, c in leans.most_common(2)
                    ],
                    "keys": [dirs[i].name for i in idx],
                }
            )
        out_pieces.sort(key=lambda p: -p["disputed"])
        shelves.append(
            {
                "name": SHELVES[s][1],
                "size": len(m),
                "disputed": round(sum(p["disputed"] * p["size"] for p in out_pieces) / len(m), 3),
                "pieces": out_pieces,
            }
        )
    shelves.sort(key=lambda s: -s["disputed"])
    posts: dict[str, dict[str, Any]] = {}
    for d in dirs:
        f = d / "read.json"
        r = cast(dict[str, Any], json.loads(f.read_text())) if f.exists() else {}
        url = str(r.get("url") or "")
        posts[d.name] = {
            "label": label(d),
            "source": "instagram" if "instagram.com" in url else "tiktok",
            "url": url,
            **_media(d),
        }
    out.write_text(json.dumps({"target": target, "shelves": shelves, "posts": posts}))
    print(f"{sum(len(s['pieces']) for s in shelves)} pieces over {len(shelves)} shelves -> {out}")
    for sh in shelves:
        print(f"\n{sh['name']} ({sh['size']}), disputed {sh['disputed']:.0%}")
        for p in sh["pieces"]:
            lean = ", ".join(f"{q['shelf']} {q['posts']}" for q in p["leans"])
            print(f"  {p['id']:>6} {p['size']:4d}  {p['disputed']:4.0%}  {p['name']}  [{lean}]")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--k", type=int, default=24)
    ap.add_argument("--show", type=int, default=4)
    ap.add_argument("--out", default=None)
    # Re-cluster one group of an earlier run, centered on that group alone.
    ap.add_argument("--within", type=int, default=None, help="group number in themes.json")
    # Cut each shelf into pieces of about this many posts for the /themes picker.
    ap.add_argument("--pieces", type=int, default=None, metavar="SIZE")
    a = ap.parse_args()
    if a.pieces:
        pieces(a.pieces, Path(a.out or CONTENT / "pieces.json").expanduser())
        return
    dirs, x = load()
    out = a.out or str(CONTENT / ("themes.json" if a.within is None else f"themes-{a.within}.json"))
    if a.within is not None:
        keep = set(
            json.loads((CONTENT / "themes.json").read_text())["groups"][a.within - 1]["keys"]
        )
        sel = [i for i, d in enumerate(dirs) if d.name in keep]
        dirs, x = [dirs[i] for i in sel], x[sel]
    x = x - x.mean(0)
    x /= np.linalg.norm(x, axis=1, keepdims=True)
    z = cast(NDArray[np.float64], hierarchy.linkage(pdist(x, "cosine"), "average"))  # pyright: ignore[reportUnknownMemberType]
    lab = cast(NDArray[np.int32], hierarchy.fcluster(z, a.k, "maxclust"))  # pyright: ignore[reportUnknownMemberType]
    docs = [words(d) for d in dirs]
    df: Counter[str] = Counter()
    for c in docs:
        df.update(c)
    n = len(dirs)
    groups: list[dict[str, Any]] = []
    for g in sorted(set(lab), key=lambda g: -(lab == g).sum()):
        idx: list[int] = np.flatnonzero(lab == g).tolist()
        cen = x[idx].mean(0)
        ranks: list[int] = np.argsort(-(x[idx] @ cen)).tolist()
        order = [idx[j] for j in ranks]
        tf: Counter[str] = Counter()
        for i in idx:
            tf.update(docs[i])
        # Words far more common inside the group than across all posts.
        terms = sorted(
            (w for w in tf if tf[w] >= max(3, len(idx) // 10)),
            key=lambda w: -(tf[w] / len(idx)) * np.log(n / df[w]),
        )[:10]
        groups.append(
            {
                "size": len(idx),
                "coherence": round(float(np.linalg.norm(cen)), 3),
                "terms": terms,
                "examples": [
                    {"key": dirs[i].name, "label": label(dirs[i]), "summary": summary(dirs[i])}
                    for i in order[: a.show]
                ],
                "keys": [dirs[i].name for i in idx],
            }
        )
    Path(out).expanduser().write_text(
        json.dumps({"k": a.k, "within": a.within, "groups": groups}, indent=1)
    )
    for k, g in enumerate(groups, 1):
        print(f"\n== {k}. n={g['size']} coherence={g['coherence']}  {', '.join(g['terms'])}")
        for e in g["examples"]:
            print(f"   {e['label']}\n      {e['summary']}")


if __name__ == "__main__":
    main()

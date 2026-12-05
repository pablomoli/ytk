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


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--k", type=int, default=24)
    ap.add_argument("--show", type=int, default=4)
    ap.add_argument("--out", default=None)
    # Re-cluster one group of an earlier run, centered on that group alone.
    ap.add_argument("--within", type=int, default=None, help="group number in themes.json")
    a = ap.parse_args()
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

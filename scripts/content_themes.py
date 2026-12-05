"""Themes in the content pass: cluster every post's content vector, show what each group holds.

    uv run python scripts/content_themes.py [--k 24] [--show 4] [--out ~/.ytk/content/themes.json]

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
from typing import Any

import numpy as np
from scipy.cluster.hierarchy import fcluster, linkage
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


def load() -> tuple[list[Path], np.ndarray]:
    dirs = sorted(p.parent for p in CONTENT.glob("*/vectors.npz"))
    vecs = np.stack([np.load(d / "vectors.npz")["content"] for d in dirs]).astype(np.float64)
    return dirs, vecs


def label(d: Path) -> str:
    """How the hub shows a post: its author and the start of its caption."""
    r = json.loads((d / "read.json").read_text()) if (d / "read.json").exists() else {}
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
    ap.add_argument("--out", default=str(CONTENT / "themes.json"))
    a = ap.parse_args()
    dirs, x = load()
    x = x - x.mean(0)
    x /= np.linalg.norm(x, axis=1, keepdims=True)
    z = linkage(pdist(x, "cosine"), "average")
    lab = fcluster(z, a.k, "maxclust")
    docs = [words(d) for d in dirs]
    df: Counter[str] = Counter()
    for c in docs:
        df.update(c)
    n = len(dirs)
    groups: list[dict[str, Any]] = []
    for g in sorted(set(lab), key=lambda g: -(lab == g).sum()):
        idx = np.flatnonzero(lab == g)
        cen = x[idx].mean(0)
        order = idx[np.argsort(-(x[idx] @ cen))]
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
    Path(a.out).expanduser().write_text(json.dumps({"k": a.k, "groups": groups}, indent=1))
    for k, g in enumerate(groups, 1):
        print(f"\n== {k}. n={g['size']} coherence={g['coherence']}  {', '.join(g['terms'])}")
        for e in g["examples"]:
            print(f"   {e['label']}\n      {e['summary']}")


if __name__ == "__main__":
    main()

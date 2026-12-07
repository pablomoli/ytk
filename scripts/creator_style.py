"""Does each creator have a look of their own?

    uv run python scripts/creator_style.py [fewest posts]

For every creator with enough saved posts: hold one post out, and ask how high it ranks among all
other posts by closeness to the creator's remaining posts. 0.5 is chance, 1 is "always nearest".
The same is asked of made-up creators (random posts, same sizes) as the floor. Read-only.
"""

from __future__ import annotations

import json
import sys
from collections import defaultdict

import numpy as np

from ytk.ui import words


def held_out(x: np.ndarray, groups: list[list[int]]) -> list[float]:
    """Per group: mean rank (as AUC) of each member against outsiders, by closeness to the rest."""
    out = []
    n = len(x)
    for g in groups:
        inside = np.zeros(n, dtype=bool)
        inside[g] = True
        aucs = []
        for i in g:
            rest = [j for j in g if j != i]
            sim = x @ x[rest].mean(axis=0)
            aucs.append(float((sim[i] > sim[~inside]).mean()))
        out.append(float(np.mean(aucs)))
    return out


def main() -> None:
    fewest = int(sys.argv[1]) if len(sys.argv) > 1 else 5
    v = words.views(wait=True)
    assert v is not None
    by: dict[str, list[int]] = defaultdict(list)
    for i, k in enumerate(v.keys):
        f = words.CONTENT / k / "read.json"
        if f.is_file():
            by[str(json.loads(f.read_text()).get("author") or "")].append(i)
    by.pop("", None)
    names = sorted((a for a, g in by.items() if len(g) >= fewest), key=lambda a: -len(by[a]))
    groups = [by[a] for a in names]
    rng = np.random.default_rng(0)
    fake = [
        rng.choice(len(v.keys), len(g), replace=False).tolist() for g in groups for _ in range(20)
    ]
    print(
        f"{len(by)} creators over {sum(map(len, by.values()))} posts; {len(names)} have {fewest}+ posts"
    )
    table = {}
    for f in words.ALL_SPACES:
        x = words._unit(v.spaces[f])
        real, null = np.array(held_out(x, groups)), np.array(held_out(x, fake))
        table[f] = real
        bar = np.quantile(null, 0.95)
        print(
            f"{words.NAMES[f]:<12} creators {np.median(real):.2f} median, "
            f"made-up {np.median(null):.2f} (95th pct {bar:.2f}), "
            f"{(real > bar).sum()} of {len(real)} creators above it"
        )
    print(
        f"\n{'creator':<26}{'posts':>6}"
        + "".join(f"{words.NAMES[f][:10]:>12}" for f in words.ALL_SPACES)
    )
    for n, a in enumerate(names):
        print(
            f"{a[:25]:<26}{len(by[a]):>6}"
            + "".join(f"{table[f][n]:>12.2f}" for f in words.ALL_SPACES)
        )


if __name__ == "__main__":
    main()

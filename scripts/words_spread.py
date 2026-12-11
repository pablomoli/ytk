"""Does an answer help more when its nearest posts are pushed the same way at a small weight?

    uv run python scripts/words_spread.py [splits]

For every taught word: hide 40% of its answers, train on a few of the rest (5 to 80 a side), and
score the hidden ones. Each row compares the plain model with ones that also count the nearest
posts of every answer. Read-only: it changes nothing a word has learned.
"""

from __future__ import annotations

import sys
import time

import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score
from sklearn.model_selection import cross_val_score

from ytk.ui import words

SIZES = (5, 10, 20, 40, 80)
# name -> (how many of the kin groups must call a post near, weight of a full answer, neighbors)
WAYS = {
    "any model, 0.15": (1, 0.15, 5),
    "two agree, 0.15": (2, 0.15, 5),
    "two agree, 0.30": (2, 0.30, 5),
    "two agree, 0.30, 10 near": (2, 0.30, 10),
    "three agree, 0.30": (3, 0.30, 10),
}


def near_of(kin: dict, k: int) -> list[dict[int, int]]:
    """Per post: its neighbors, each with how many models call it one of the k nearest."""
    n = len(kin["keys"])
    out: list[dict[int, int]] = [{} for _ in range(n)]
    for rows in kin["near"].values():
        for i, row in enumerate(rows):
            for j in row[:k]:
                out[i][j] = out[i].get(j, 0) + 1
    return out


def score(v, pos, neg, test, y_test, spread, skill_from=None):
    rows = np.array(pos + neg)
    y = np.r_[np.ones(len(pos)), np.zeros(len(neg))]
    w = np.r_[np.full(len(pos), 0.5 / len(pos)), np.full(len(neg), 0.5 / len(neg))] * len(rows)
    extra, ey, ew = [], [], []
    if spread is not None:
        near, need, weight = spread
        taken = set(pos) | set(neg)
        for group, label in ((pos, 1.0), (neg, 0.0)):
            each = 0.5 / len(group) * len(rows)
            for i in group:
                for j, votes in near[i].items():
                    if votes >= need and j not in taken:
                        extra.append(j)
                        ey.append(label)
                        ew.append(weight * each * votes / 4)
    blend, skills = np.zeros(len(test)), skill_from or {}
    total = 0.0
    for f in words.ALL_SPACES:
        x = v.spaces[f]
        m = LogisticRegression(alpha=10.0, max_iter=1000)
        if f not in skills:
            folds = min(5, len(pos), len(neg))
            skills[f] = float(
                np.mean(
                    cross_val_score(
                        m, x[rows], y, cv=folds, scoring="roc_auc", params={"sample_weight": w}
                    )
                )
            )
        m.fit(
            np.r_[x[rows], x[extra]] if extra else x[rows], np.r_[y, ey], sample_weight=np.r_[w, ew]
        )
        share = max(skills[f] - 0.5, 0.0) + 1e-3
        blend += share * m.predict_proba(x[test])[:, 1]
        total += share
    return roc_auc_score(y_test, blend / total), skills, len(extra)


def main() -> None:
    splits = int(sys.argv[1]) if len(sys.argv) > 1 else 8
    v = words.views(wait=True)
    kin = words.kin()
    assert v is not None and kin is not None
    index = v.index()
    nears = {k: near_of(kin, k) for k in {way[2] for way in WAYS.values()}}
    gain: dict[tuple[str, int], list[float]] = {}
    plain: dict[int, list[float]] = {}
    added: dict[tuple[str, int], list[int]] = {}
    t = time.perf_counter()
    todo = [w["slug"] for w in words.list_words()]
    for wi, slug in enumerate(todo):
        w = words.load_word(slug)
        yes = [index[k] for k in w["yes"] if k in index]
        no = [index[k] for k in w["seen"] + w["no"] if k in index]
        for s in range(splits):
            rng = np.random.default_rng(s)
            yes_s, no_s = list(rng.permutation(yes)), list(rng.permutation(no))
            hy, hn = int(len(yes_s) * 0.4), int(len(no_s) * 0.4)
            test = np.array(yes_s[:hy] + no_s[:hn])
            y_test = np.r_[np.ones(hy), np.zeros(hn)]
            for n in SIZES:
                if len(yes_s) - hy < n or len(no_s) - hn < n:
                    continue
                pos, neg = yes_s[hy : hy + n], no_s[hn : hn + n]
                base, skills, _ = score(v, pos, neg, test, y_test, None)
                plain.setdefault(n, []).append(base)
                for name, (need, weight, k) in WAYS.items():
                    got, _, count = score(
                        v, pos, neg, test, y_test, (nears[k], need, weight), dict(skills)
                    )
                    gain.setdefault((name, n), []).append(got - base)
                    added.setdefault((name, n), []).append(count)
        print(f"{wi + 1}/{len(todo)} {slug}, {time.perf_counter() - t:.0f} s in", flush=True)
    print(f"\n{'answers a side':<26}" + "".join(f"{n:>14}" for n in SIZES))
    print(f"{'plain model, AUC':<26}" + "".join(f"{np.mean(plain[n]):>14.3f}" for n in SIZES))
    for name in WAYS:
        cells = []
        for n in SIZES:
            g = np.array(gain[(name, n)])
            cells.append(f"{g.mean():+.3f} ±{g.std() / np.sqrt(len(g)):.3f}")
        print(f"{name:<26}" + "".join(f"{c:>14}" for c in cells))
        print(
            f"{'  posts pushed':<26}"
            + "".join(f"{np.mean(added[(name, n)]):>14.0f}" for n in SIZES)
        )


if __name__ == "__main__":
    main()

"""How few yes answers does a word need before its picks beat a random draw?

    uv run python scripts/words_warmup.py [splits]

For every taught word: hide 40% of its answers, train on k of the rest (with six skipped posts
per yes, about one page's share), and score the hidden ones. AUC is how well the model orders
hidden yes over hidden skips; lift is the yes share of its 14 surest hidden posts over the
hidden base rate (1.0 = no better than random). Read-only: it changes nothing a word has learned.
"""

from __future__ import annotations

import random
import sys
import time
from typing import cast

import numpy as np
from sklearn.metrics import roc_auc_score  # type: ignore[reportMissingTypeStubs]

from ytk.ui import words

SIZES = (2, 3, 5, 10, 20)
PER_YES = 6  # skipped posts a page brings along with each yes
TOP = 14  # one page


def main() -> None:
    splits = int(sys.argv[1]) if len(sys.argv) > 1 else 5
    v = words.views(wait=True)
    assert v is not None
    index = v.index()
    words.WARMUP = 1  # the gate under test
    print(f"{'word':<22}{'yes':>5}{'neg':>6}  " + "  ".join(f"k={k:<3} AUC  lift" for k in SIZES))
    table: dict[int, list[tuple[float, float]]] = {k: [] for k in SIZES}
    for w in words.list_words():
        d = words.load_word(w["slug"])
        yes = [k for k in d["yes"] if k in index]
        neg = [k for k in d["seen"] + d["no"] if k in index]
        if len(yes) < 30 or len(neg) < 100:
            continue
        row: list[str] = []
        t0 = time.perf_counter()
        for k in SIZES:
            got: list[tuple[float, float]] = []
            for s in range(splits):
                rng = random.Random(s)
                y, n = yes[:], neg[:]
                rng.shuffle(y)
                rng.shuffle(n)
                hy, ty = y[: int(len(y) * 0.4)], y[int(len(y) * 0.4) :]
                hn, tn = n[: int(len(n) * 0.4)], n[int(len(n) * 0.4) :]
                m = words.fit(v, ty[:k], tn[: PER_YES * k])
                assert m is not None
                p = m.proba["all"]
                hs = np.array([p[index[x]] for x in hy + hn])
                lab = np.r_[np.ones(len(hy)), np.zeros(len(hn))]
                auc = float(cast(float, roc_auc_score(lab, hs)))  # type: ignore[reportUnknownArgumentType]
                top = np.argsort(-hs)[:TOP]
                lift = float(lab[top].mean() / lab.mean())
                got.append((auc, lift))
            a, li = np.mean(got, axis=0)
            table[k].append((a, li))
            row.append(f"     {a:.2f} {li:5.1f}")
        print(f"{w['name'][:21]:<22}{len(yes):>5}{len(neg):>6}  " + "".join(row), end="")
        print(f"   ({time.perf_counter() - t0:.0f}s)", flush=True)
    print(
        f"{'mean':<33}  "
        + "".join(
            f"     {np.mean([a for a, _ in table[k]]):.2f} "
            f"{np.mean([li for _, li in table[k]]):5.1f}"
            for k in SIZES
        )
    )


if __name__ == "__main__":
    main()

"""Read a finished pairs sitting as liked and not-liked posts.

    uv run python scripts/pairs_read.py

Both sides of a "both" and the winner of a choice are liked; both sides of a "neither" are
not. Prints how far the answers repeat, how well each model and each taught word separates
the two groups on subjects held out of the fit, and the same for the readout's measures.
"""

from __future__ import annotations

import collections
from typing import Any

import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score
from sklearn.model_selection import GroupKFold

from ytk.ui import pairs, words


def main() -> None:
    root = words.CONTENT
    trials = pairs.queue(root)["trials"]
    done = pairs.standing(root)
    flip = {"left": "right", "right": "left"}
    again = [
        (done[t["repeat_of"]]["choice"], done[t["id"]]["choice"]) for t in trials if t["repeat_of"]
    ]
    same = sum(flip.get(b, b) == a for a, b in again)
    print(f"repeats: {same} of {len(again)} the same  {again}")
    like: dict[str, Any] = {}
    no: dict[str, Any] = {}
    lose: dict[str, Any] = {}
    for t in trials:
        if t["repeat_of"] or t["id"] not in done:
            continue
        c = done[t["id"]]["choice"]
        if c == "both":
            like[t["left"]] = like[t["right"]] = t
        elif c == "neither":
            no[t["left"]] = no[t["right"]] = t
        elif c in flip:
            like[t[c]] = t
            lose[t[flip[c]]] = t
    print(f"liked {len(like)}, not {len(no)}, lost a choice {len(lose)}")
    v = words.views(root, wait=True)
    assert v is not None
    at = v.index()
    keys = [*like, *no]
    y = np.r_[np.ones(len(like)), np.zeros(len(no))]
    group = np.array([(like.get(k) or no[k])["subject"] for k in keys])
    rows = [at[k] for k in keys]
    for name in [*pairs.IMAGE, "text", "all image"]:
        x = np.hstack([v.spaces[s] for s in pairs.IMAGE]) if name == "all image" else v.spaces[name]
        p = np.zeros(len(y))
        for tr, te in GroupKFold(6).split(x[rows], y, group):
            fit = LogisticRegression(alpha=10.0, max_iter=2000, class_weight="balanced")
            p[te] = fit.fit(x[rows][tr], y[tr]).decision_function(x[rows][te])
        print(f"  liked over not, subjects held out, {name:10s} AUC {roc_auc_score(y, p):.3f}")
    x = np.hstack([v.spaces[s] for s in pairs.IMAGE])
    fit = LogisticRegression(alpha=10.0, max_iter=2000, class_weight="balanced").fit(x[rows], y)
    score = fit.decision_function(x)
    pct = np.argsort(np.argsort(score)) / len(score)
    print(
        f"  posts that lost a choice sit at archive percentile {np.mean([pct[at[k]] for k in lose]):.2f}"
    )
    for w in words.list_words(root):
        p = words.scores(w["slug"], root).get("p") or {}
        a, b = [p[k] for k in like if k in p], [p[k] for k in no if k in p]
        if a and b:
            auc = roc_auc_score([1] * len(a) + [0] * len(b), a + b)
            print(f"  word {w['name']:16s} AUC liked over not {auc:.3f}")
    d = pairs.described(root)
    for m in pairs.MEASURES:
        a = [d[k][m] for k in like if d.get(k, {}).get(m) is not None]
        b = [d[k][m] for k in no if d.get(k, {}).get(m) is not None]
        auc = roc_auc_score([1] * len(a) + [0] * len(b), a + b)
        print(f"  measure {m:8s} AUC liked over not {auc:.3f}  ({len(a)} liked, {len(b)} not)")
    kind = lambda ks: dict(collections.Counter(pairs._kind(root / k) for k in ks))
    print("formats liked", kind(like), "not", kind(no))
    by = words.creators(root)
    for t in trials:
        r = done.get(t["id"])
        if r and r["reason"]:
            print(f"\n{t['id']} {r['choice']}: {r['reason']}")
            for k in (t["left"], t["right"]):
                text = (root / k / "content.txt").read_text()[:140].replace("\n", " ")
                print(f"   {k} by {by.get(k)}: {text}")


if __name__ == "__main__":
    main()

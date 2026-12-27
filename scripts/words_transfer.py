"""Can a taught word find posts the owner endorsed from creators it never saw while learning?

    uv run python scripts/words_transfer.py

Per word, the answered posts are split five ways twice: by post (the easy case: the same
creator's other posts are in training) and by creator (every post of a held-out creator is
unseen). Each split is scored by the live fit, the live fit without the neighbor push, and two
plain rankers: closeness to the mean yes post minus the mean not post, per model, blended
evenly; and the best single model of those. Skips count as "not", as they do live. Read-only.
"""

from __future__ import annotations

import numpy as np
from scipy.stats import rankdata
from sklearn.metrics import roc_auc_score
from sklearn.model_selection import GroupKFold, StratifiedKFold

from ytk.ui import words as w


def centroid(v: w.Views, pos: list[int], neg: list[int]) -> dict[str, np.ndarray]:
    """Every post's closeness to the mean yes post minus the mean not post, per model."""
    out = {}
    for f in w.ALL_SPACES:
        x = w._unit(v.spaces[f])
        out[f] = x @ (x[pos].mean(0) - x[neg].mean(0))
    return out


def rank(a: np.ndarray) -> np.ndarray:
    """Place among every post in the archive, ties sharing a place: what the page would order."""
    return rankdata(a, method="average") / len(a)


def main() -> None:
    v = w.views(wait=True)
    assert v is not None
    index = v.index()
    who = w.creators()
    spread = w.SPREAD
    w.WARMUP = 1
    rows = []
    for d in w.list_words():
        x = w.load_word(d["slug"])
        yes = [k for k in x["yes"] if k in index]
        soft = [k for k in x["seen"] if k in index]
        firm = [k for k in x["no"] if k in index]
        keys = np.array(yes + soft + firm)
        y = np.r_[np.ones(len(yes)), np.zeros(len(soft) + len(firm))]
        groups = np.array([who.get(k, k) for k in keys])
        kind = np.array(["yes"] * len(yes) + ["soft"] * len(soft) + ["firm"] * len(firm))
        for name, folds in (
            ("by post", StratifiedKFold(5, shuffle=True, random_state=0).split(keys, y)),
            ("by creator", GroupKFold(5).split(keys, y, groups)),
        ):
            got: dict[str, list[float]] = {}
            dropped = 0
            for tr, te in folds:
                if len(set(y[te])) < 2:
                    dropped += 1
                    continue
                pick = lambda kd: [str(k) for k in keys[tr][kind[tr] == kd]]
                test = np.array([index[k] for k in keys[te]])
                for label, s in (("live fit", spread), ("no push", 0.0)):
                    w.SPREAD = s
                    m = w.fit(v, pick("yes"), pick("soft"), pick("firm"))
                    assert m is not None
                    got.setdefault(label, []).append(roc_auc_score(y[te], m.proba["all"][test]))
                pos = [index[k] for k in pick("yes")]
                neg = [index[k] for k in pick("soft") + pick("firm")]
                c = centroid(v, pos, neg)
                even = np.mean([rank(c[f]) for f in w.ALL_SPACES], axis=0)[test]
                got.setdefault("even blend", []).append(roc_auc_score(y[te], even))
                best = max(roc_auc_score(y[te], c[f][test]) for f in w.ALL_SPACES)
                got.setdefault("best single (peeks)", []).append(best)
                # the same two rankers on yes against firm no only, where a fold has both
                hard = (kind[te] != "soft") & (len(set(y[te][kind[te] != "soft"])) == 2)
                if hard.sum() >= 8:
                    got.setdefault("firm: live", []).append(
                        roc_auc_score(y[te][hard], m.proba["all"][test][hard])
                    )
                    got.setdefault("firm: even", []).append(roc_auc_score(y[te][hard], even[hard]))
            rows.append((d["name"], name, len(yes), len(soft) + len(firm), len(set(groups)), got))
            print(
                f"{d['name']:<14}{name:<12}"
                + "".join(f"{k} {np.mean(a):.3f}  " for k, a in got.items())
                + (f"({dropped} folds dropped)" if dropped else ""),
                flush=True,
            )
    w.SPREAD = spread
    print()
    for name in ("by post", "by creator"):
        sel = [r for r in rows if r[1] == name]
        print(
            f"{name:<12} mean over {len(sel)} words: "
            + ", ".join(
                f"{k} {np.mean([np.mean(r[5][k]) for r in sel if k in r[5]]):.3f}"
                for k in (
                    "live fit",
                    "no push",
                    "even blend",
                    "best single (peeks)",
                    "firm: live",
                    "firm: even",
                )
            )
        )


if __name__ == "__main__":
    main()

"""Section 77: what the first pairs sitting can and cannot say.

    uv run python scripts/e77_pairs.py        # ~/.ytk/replications/77-pairs/ + the sidecar

Four questions over the December 7 sitting (96 answers): does a pair that looks different
make a pick more likely; do the taught words, refit with every post of the sitting removed,
agree with the picks and with the both/neither verdicts; what the test registered before the
sitting returns and what it could have detected; and whether the readout's measures (color,
cuts, motion) lean the way the owner's typed reasons do.
"""

from __future__ import annotations

import json
import math
import sys
import time
from pathlib import Path

import numpy as np
from scipy.stats import binomtest, fisher_exact, rankdata
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from ytk.ui import pairs, words

OUT = Path.home() / ".ytk" / "replications" / "77-pairs"
SIDECAR = Path(__file__).resolve().parents[1] / "docs" / "assets" / "77-pairs" / "results.json"
EYES = ["siglip2", "radio", "dinov3", "csd"]
SPACES = ["text", *EYES]
C = 0.1  # the same fit as section 76, so the words here are the words measured there
SHUFFLES = 2000


def wilson(k: int, n: int, z: float = 1.96) -> list[float]:
    if n == 0:
        return [0.0, 1.0]
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return [round(c - h, 4), round(c + h, 4)]


def power(n: int, acc: float, alpha: float = 0.05) -> float:
    """Chance a two-sided binomial test at `alpha` rejects a coin when the truth is `acc`."""
    reject = [k for k in range(n + 1) if binomtest(k, n).pvalue <= alpha]
    return float(sum(math.comb(n, k) * acc**k * (1 - acc) ** (n - k) for k in reject))


def main() -> None:
    t0 = time.monotonic()
    v = words.views(wait=True)
    assert v is not None
    at = v.index()
    trials = pairs.queue()["trials"]
    done = pairs.standing()
    sitting = {k for t in trials for k in (t["left"], t["right"])}
    flip = {"left": "right", "right": "left"}
    first = [(t, done[t["id"]]) for t in trials if t["id"] in done and t["repeat_of"] is None]
    picks = [(t, r) for t, r in first if r["choice"] in flip]
    repeats = [
        (done[t["repeat_of"]]["choice"], done[t["id"]]["choice"])
        for t in trials
        if t["repeat_of"] and t["id"] in done and t["repeat_of"] in done
    ]

    # 1. does a pair that looks different make a pick more likely
    arm = {}
    for a in ("apart", "control"):
        rs = [r["choice"] for t, r in first if t["arm"] == a]
        arm[a] = {c: rs.count(c) for c in ("left", "right", "both", "neither")} | {"n": len(rs)}
    table = [
        [arm[a]["left"] + arm[a]["right"], arm[a]["n"] - arm[a]["left"] - arm[a]["right"]]
        for a in ("apart", "control")
    ]
    odds, p_arm = fisher_exact(table)

    # 2. the taught words, refit without any post of the sitting
    liked, nots = {}, {}
    for t, r in first:
        c = r["choice"]
        if c == "both":
            liked[t["left"]] = liked[t["right"]] = t["id"]
        elif c == "neither":
            nots[t["left"]] = nots[t["right"]] = t["id"]
        elif c in flip:
            liked[t[c]] = t["id"]
    verdict_keys = [k for k in [*liked, *nots] if k in at and not (k in liked and k in nots)]
    vy = np.array([k in liked for k in verdict_keys], dtype=int)
    vtrial = np.array([liked.get(k) or nots[k] for k in verdict_keys])
    rng = np.random.default_rng(77)
    trial_ids = np.unique(vtrial)
    rows_of = {g: np.flatnonzero(vtrial == g) for g in trial_ids}

    word_rows, arrays = [], {}
    for d in words.list_words():
        x = words.load_word(d["slug"])
        yes = [k for k in dict.fromkeys(x["yes"]) if k in at and k not in sitting]
        nots_w = [
            k
            for k in dict.fromkeys(x["seen"] + x["no"])
            if k in at and k not in sitting and k not in yes
        ]
        dropped = len(set(x["yes"] + x["seen"] + x["no"]) & sitting)
        idx = np.array([at[k] for k in yes + nots_w])
        y = np.r_[np.ones(len(yes)), np.zeros(len(nots_w))]
        pct = {}
        for m in SPACES:
            fit = LogisticRegression(C=C, class_weight="balanced", max_iter=3000)
            s = fit.fit(v.spaces[m][idx], y).decision_function(v.spaces[m])
            pct[m] = rankdata(s) / len(s)
        pct["pictures"] = np.mean([pct[m] for m in EYES], axis=0)
        row = {"slug": d["slug"], "name": d["name"], "yes": len(yes), "not": len(nots_w)}
        row["sitting_answers_dropped"] = dropped
        for m in ["pictures", *SPACES]:
            p = pct[m]
            agree = [p[at[t[r["choice"]]]] > p[at[t[flip[r["choice"]]]]] for t, r in picks]
            k, n = int(sum(agree)), len(agree)
            sv = p[[at[k_] for k_ in verdict_keys]]
            auc = float(roc_auc_score(vy, sv))
            null = np.array([roc_auc_score(rng.permutation(vy), sv) for _ in range(SHUFFLES)])
            boot = []
            for _ in range(SHUFFLES):
                ix = np.concatenate([rows_of[g] for g in rng.choice(trial_ids, len(trial_ids))])
                if 0 < vy[ix].sum() < len(ix):
                    boot.append(roc_auc_score(vy[ix], sv[ix]))
            row[m] = {
                "agree": k,
                "of": n,
                "agree_ci95": wilson(k, n),
                "agree_p": round(float(binomtest(k, n).pvalue), 4),
                "verdict_auc": round(auc, 4),
                "verdict_ci95": [round(float(q), 4) for q in np.percentile(boot, [2.5, 97.5])],
                "verdict_null95": [round(float(q), 4) for q in np.percentile(null, [2.5, 97.5])],
            }
            arrays[f"{d['slug']}__{m}__null"] = null.astype(np.float32)
            arrays[f"{d['slug']}__{m}__pct"] = p.astype(np.float32)
        word_rows.append(row)
        print(
            f"{d['name']:<17} pictures agree {row['pictures']['agree']}/{row['pictures']['of']}"
            f"  verdict AUC {row['pictures']['verdict_auc']:.3f}"
            f"  text agree {row['text']['agree']}/{row['text']['of']}"
            f"  verdict {row['text']['verdict_auc']:.3f}  (dropped {dropped})",
            flush=True,
        )

    # 3. the registered test: the readout's own fit, its own split, its own minimum
    xi = np.hstack([v.spaces[s] for s in pairs.IMAGE])

    def diffs(split: str):
        use = [(t, r) for t, r in picks if t["split"] == split]
        dd = np.array([xi[at[t["left"]]] - xi[at[t["right"]]] for t, _ in use])
        return dd, np.array([int(r["choice"] == "left") for _, r in use])

    (dtr, ytr), (dte, yte) = diffs("train"), diffs("test")
    way = pairs._direction(np.vstack([dtr, -dtr]), np.r_[ytr, 1 - ytr])
    wins = int(((dte @ way > 0) == (yte == 1)).sum())
    registered = {
        "declared_minimum_test_picks": 8,
        "test_pairs": sum(t["split"] == "test" and t["repeat_of"] is None for t in trials),
        "test_picks": len(yte),
        "train_picks": len(ytr),
        "met_minimum": len(yte) >= 8,
        "wins": wins,
        "p": round(float(binomtest(wins, len(yte)).pvalue), 4),
    }
    need = {}
    for acc in (0.6, 0.65, 0.7, 0.75, 0.8):
        n = next(n for n in range(5, 400) if power(n, acc) >= 0.8)
        need[str(acc)] = n
    curve = {
        str(n): [round(power(n, a), 4) for a in np.linspace(0.5, 0.95, 46)]
        for n in (len(yte), len(picks), 60, 120)
    }

    # 4. the readout's measures against a coin, with the owner's reasons beside them
    ro = pairs.readout()
    measures = [
        {
            "measure": m["measure"],
            "more_label": m["more_label"],
            "more": m["all"]["more"],
            "of": m["all"]["of"],
            "ci95": wilson(m["all"]["more"], m["all"]["of"]),
            "p": m["all"]["p"],
            "added_after_reasons": m["measure"] in ("cuts", "motion"),
        }
        for m in ro["measures"]
    ]

    meta = {
        "drawn": time.strftime("%Y-%m-%d"),
        "sitting": {
            "answered": len(first) + len(repeats),
            "first_showings": len(first),
            "choices": {
                c: sum(r["choice"] == c for _, r in first)
                for c in ("left", "right", "both", "neither")
            },
            "picks": len(picks),
            "left_share": round(sum(r["choice"] == "left" for _, r in picks) / len(picks), 3),
            "repeats_same": sum(a == flip.get(b, b) for a, b in repeats),
            "repeats": len(repeats),
            "subjects": len({t["subject"] for t, _ in first}),
            "liked_posts": int(vy.sum()),
            "not_posts": int(len(vy) - vy.sum()),
        },
        "arms": arm,
        "arm_test": {"odds_ratio": round(float(odds), 3), "p": round(float(p_arm), 4)},
        "words": word_rows,
        "registered": registered,
        "picks_needed_for_80pct_power": need,
        "power_curve": {"acc": [round(a, 3) for a in np.linspace(0.5, 0.95, 46)], "by_n": curve},
        "measures": measures,
        "C": C,
        "shuffles": SHUFFLES,
        "posts_in_archive": len(v.keys),
    }
    OUT.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(OUT / "results.npz", **arrays)
    (OUT / "results.json").write_text(json.dumps(meta, indent=1))
    (OUT / "pairs.json").write_text(
        json.dumps(
            [
                {
                    "trial": t["id"],
                    "left": t["left"],
                    "right": t["right"],
                    "choice": r["choice"],
                    "arm": t["arm"],
                    "split": t["split"],
                    "subject": t["subject"],
                    "reason": r.get("reason", ""),
                    "at": {k: at[k] for k in (t["left"], t["right"]) if k in at},
                }
                for t, r in first
            ]
        )
    )
    SIDECAR.parent.mkdir(parents=True, exist_ok=True)
    SIDECAR.write_text(json.dumps(meta, indent=1))
    print(
        f"arms: apart {arm['apart']}, control {arm['control']}, Fisher p {p_arm:.3f}\n"
        f"registered: {registered}\nneed for 80% power: {need}\n"
        f"wrote {OUT} in {(time.monotonic() - t0) / 60:.1f} min",
        flush=True,
    )


if __name__ == "__main__":
    main()

"""Section 76: is each taught word a look or a subject? Which of five spaces ranks the owner's
answers best on creators it never saw.

    uv run python scripts/e76_word_eyes.py            # ~/.ytk/replications/76-word-eyes/
    uv run python scripts/e76_word_eyes.py --quick    # 4 repeats, 20 shuffles: a smoke run

Per word and per space (text and four image models, each 128 standardized axes, plus all five
joined), a balanced logistic fit is trained on four fifths of the creators and scores the whole
archive; each held-out post gets its percentile among all posts, averaged over repeated creator
splits. AUC of yes against not (skips and firm noes) on those percentiles is the observation.
The null refits on shuffled labels; the interval resamples creators, paired across spaces.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

import numpy as np
from scipy.stats import rankdata
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score
from sklearn.model_selection import StratifiedGroupKFold

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from ytk.ui import words as w
from ytk.ui.themes import CONTENT

OUT = Path.home() / ".ytk" / "replications" / "76-word-eyes"
SIDECAR = Path(__file__).resolve().parents[1] / "docs" / "assets" / "76-word-eyes" / "results.json"
MODELS = ["text", "siglip2", "dinov3", "radio", "csd", "all"]
C = 0.1  # ridge strength on 128 standardized axes; --c-sweep shows the order does not hinge on it
FOLDS = 5


def fit_scores(x: np.ndarray, y: np.ndarray, tr: np.ndarray, c: float = C) -> np.ndarray:
    """Every archive post's place (0-1) under a model trained on rows `tr` of the answered set."""
    m = LogisticRegression(C=c, class_weight="balanced", max_iter=3000)
    m.fit(x[0][tr], y[tr])
    s = m.decision_function(x[1])
    return rankdata(s, method="average") / len(s)


def oof(
    x_ans: np.ndarray, x_all: np.ndarray, at: np.ndarray, y, groups, seeds, c: float = C
) -> np.ndarray:
    """Mean held-out archive percentile per answered post over creator splits `seeds`."""
    acc = np.zeros(len(y))
    for r in seeds:
        for tr, te in StratifiedGroupKFold(FOLDS, shuffle=True, random_state=r).split(
            x_ans, y, groups
        ):
            acc[te] += fit_scores((x_ans, x_all), y, tr, c)[at[te]]
    return acc / len(seeds)


def cover(key: str) -> str:
    """The frame the post is shown by: middle prepared frame, else the first slide."""
    d = CONTENT / key
    frames = sorted((d / "frames").glob("f-*.jpg"), key=lambda p: int(p.stem[2:]))
    frames = [f for f in frames if not f.name.startswith("._")]
    if frames:
        return frames[len(frames) // 2].name
    slides = sorted(p.name for p in d.glob("slide-*.webp") if not p.name.startswith("._"))
    return slides[0] if slides else ""


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--quick", action="store_true")
    ap.add_argument("--c-sweep", action="store_true")
    a = ap.parse_args()
    reps, perms, boots = (4, 20, 400) if a.quick else (20, 100, 2000)

    v = w.views(wait=True)
    assert v is not None
    index = v.index()
    who = w.creators()
    spaces = {f: v.spaces[f] for f in w.ALL_SPACES}
    spaces["all"] = np.hstack([v.spaces[f] for f in w.ALL_SPACES]) / np.sqrt(len(w.ALL_SPACES))
    rng = np.random.default_rng(76)
    OUT.mkdir(parents=True, exist_ok=True)

    words, arrays = [], {}
    todo = list(w.list_words())
    t0 = time.monotonic()
    for n, d in enumerate(todo, 1):
        x = w.load_word(d["slug"])
        yes = [k for k in dict.fromkeys(x["yes"]) if k in index]
        nots = [k for k in dict.fromkeys(x["seen"] + x["no"]) if k in index and k not in yes]
        firm = set(x["no"])
        shown: dict[str, str] = {}
        for line in (CONTENT / "words" / f"{d['slug']}.log.jsonl").read_text().splitlines():
            e = json.loads(line)
            shown.setdefault(e["key"], e["kind"])
        keys = yes + nots
        y = np.r_[np.ones(len(yes)), np.zeros(len(nots))].astype(int)
        groups = np.array([who.get(k, k) for k in keys])
        at = np.array([index[k] for k in keys])
        print(
            f"[{n}/{len(todo)}] {d['name']}: {len(yes)} yes, {len(nots)} not, "
            f"{len(set(groups))} creators",
            flush=True,
        )

        obs, pct = {}, {}
        for m in MODELS:
            pct[m] = oof(spaces[m][at], spaces[m], at, y, groups, range(reps))
            obs[m] = roc_auc_score(y, pct[m])
        if a.c_sweep:
            for c in (0.01, 1.0):
                order = sorted(
                    MODELS,
                    key=lambda m: (
                        -roc_auc_score(y, oof(spaces[m][at], spaces[m], at, y, groups, range(2), c))
                    ),
                )
                print(f"    C={c}: order {' > '.join(order)}", flush=True)

        # null: the same pipeline on shuffled answers, one creator split per shuffle
        null = np.zeros((perms, len(MODELS)))
        for p in range(perms):
            ys = rng.permutation(y)
            for j, m in enumerate(MODELS):
                null[p, j] = roc_auc_score(
                    ys, oof(spaces[m][at], spaces[m], at, ys, groups, [1000 + p])
                )

        # interval: resample creators, the same draw for every space so differences are paired
        uniq = np.unique(groups)
        rows_of = {g: np.flatnonzero(groups == g) for g in uniq}
        boot = np.full((boots, len(MODELS)), np.nan)
        for b in range(boots):
            idx = np.concatenate([rows_of[g] for g in rng.choice(uniq, len(uniq))])
            if len(set(y[idx])) < 2:
                continue
            for j, m in enumerate(MODELS):
                boot[b, j] = roc_auc_score(y[idx], pct[m][idx])
        boot = boot[~np.isnan(boot).any(1)]

        slug = d["slug"]
        arrays[f"{slug}__null"] = null
        arrays[f"{slug}__boot"] = boot
        arrays[f"{slug}__keys"] = np.array(keys)
        arrays[f"{slug}__y"] = y
        arrays[f"{slug}__firm"] = np.array([k in firm for k in keys])
        kind = np.array([shown.get(k, "seed") for k in keys])
        arrays[f"{slug}__kind"] = kind
        rnd = kind == "random"
        # selection-free check: only posts the page drew at random, scored by the same held-out fits
        random_auc = (
            {m: round(float(roc_auc_score(y[rnd], pct[m][rnd])), 4) for m in MODELS}
            if y[rnd].sum() >= 10 and (1 - y[rnd]).sum() >= 10
            else None
        )
        for m in MODELS:
            arrays[f"{slug}__pct__{m}"] = pct[m]
        lo, hi = np.percentile(boot, [2.5, 97.5], axis=0)
        j = {m: i for i, m in enumerate(MODELS)}
        diff = lambda m: boot[:, j[m]] - boot[:, j["text"]]
        words.append(
            {
                "slug": slug,
                "name": d["name"],
                "yes": len(yes),
                "not": len(nots),
                "firm_no": int(sum(k in firm for k in nots)),
                "creators": len(uniq),
                "random_shown": {"yes": int(y[rnd].sum()), "not": int((1 - y[rnd]).sum())},
                "random_auc": random_auc,
                "auc": {m: round(float(obs[m]), 4) for m in MODELS},
                "ci95": {
                    m: [round(float(lo[i]), 4), round(float(hi[i]), 4)]
                    for i, m in enumerate(MODELS)
                },
                "null95": {
                    m: round(float(np.percentile(null[:, i], 95)), 4) for i, m in enumerate(MODELS)
                },
                "style_minus_text": {
                    "obs": round(float(obs["csd"] - obs["text"]), 4),
                    "ci95": [round(float(q), 4) for q in np.percentile(diff("csd"), [2.5, 97.5])],
                    "p_le_0": round(float((diff("csd") <= 0).mean()), 4),
                },
                "all_minus_text": {
                    "obs": round(float(obs["all"] - obs["text"]), 4),
                    "ci95": [round(float(q), 4) for q in np.percentile(diff("all"), [2.5, 97.5])],
                    "p_le_0": round(float((diff("all") <= 0).mean()), 4),
                },
            }
        )
        best = max(MODELS[:5], key=lambda m: obs[m])
        el = (time.monotonic() - t0) / 60
        print(
            "    "
            + "  ".join(f"{m} {obs[m]:.3f}" for m in MODELS)
            + f"  | best eye {best} | {el:.1f} min, ~{el / n * (len(todo) - n):.0f} min left",
            flush=True,
        )

    posts = {}
    for k in sorted({str(k) for s in words for k in arrays[f"{s['slug']}__keys"]}):
        r = json.loads((CONTENT / k / "read.json").read_text())
        posts[k] = {
            "creator": who.get(k, r.get("author") or ""),
            "caption": (r.get("caption") or "")[:160],
            "url": r.get("url") or "",
            "cover": cover(k),
        }
    np.savez_compressed(OUT / "results.npz", **arrays)
    (OUT / "posts.json").write_text(json.dumps(posts))
    meta = {
        "drawn": time.strftime("%Y-%m-%d"),
        "posts_in_archive": len(v.keys),
        "dims_per_space": int(v.spaces["text"].shape[1]),
        "C": C,
        "folds": FOLDS,
        "repeats": reps,
        "shuffles": perms,
        "bootstraps": int(min(len(arrays[f"{s['slug']}__boot"]) for s in words)),
        "models": MODELS,
        "words": words,
    }
    (OUT / "results.json").write_text(json.dumps(meta, indent=1))
    if not a.quick:
        SIDECAR.parent.mkdir(parents=True, exist_ok=True)
        SIDECAR.write_text(json.dumps(meta, indent=1))
    print(f"wrote {OUT}", flush=True)


if __name__ == "__main__":
    main()

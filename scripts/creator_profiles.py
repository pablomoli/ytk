"""What each most-saved creator looks and reads like, and what recurs across them.

    uv run python scripts/creator_profiles.py [fewest posts] [rows shown]

Every creator with enough saved posts is read against all other saved posts: the measured traits,
the phrase vocabulary and the taught words. A trait or phrase counts only past what the best of
many columns reaches for made-up creators of the same size. Writes ~/.ytk/creator-sheets/.
Read-only.
"""

from __future__ import annotations

import json
import sys
from collections import defaultdict
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import numpy as np
import plot_assets as pa
from PIL import Image
from scipy.stats import rankdata

from ytk.ui import words

OUT = Path.home() / ".ytk" / "creator-sheets"
COVERS = 8
SHUFFLES = 200


def ranks_of(x: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    ok = ~np.isnan(x)
    r = np.zeros_like(x, dtype=float)
    for j in range(x.shape[1]):
        r[ok[:, j], j] = rankdata(x[ok[:, j], j])
    return r, ok.astype(float)


def auc(r: np.ndarray, ok: np.ndarray, rows: np.ndarray) -> np.ndarray:
    """Per column: how often one of `rows` outranks a post outside them."""
    a = ok[rows].sum(0)
    b = ok.sum(0) - a
    with np.errstate(invalid="ignore", divide="ignore"):
        return (r[rows].sum(0) - a * (a + 1) / 2) / (a * b)


def floor(r: np.ndarray, ok: np.ndarray, size: int, rng: np.random.Generator) -> float:
    """What the furthest column from 0.5 reaches for made-up creators of this size (95th pct)."""
    far = [
        float(np.nanmax(np.abs(auc(r, ok, rng.choice(len(r), size, replace=False)) - 0.5)))
        for _ in range(SHUFFLES)
    ]
    return float(np.quantile(far, 0.95))


def main() -> None:
    fewest = int(sys.argv[1]) if len(sys.argv) > 1 else 5
    shown = int(sys.argv[2]) if len(sys.argv) > 2 else 12
    v = words.views(wait=True)
    assert v is not None
    index = v.index()
    by: dict[str, list[int]] = defaultdict(list)
    for k, who in words.creators().items():
        if k in index:
            by[who].append(index[k])
    names = sorted((a for a, g in by.items() if len(g) >= fewest), key=lambda a: -len(by[a]))
    rng = np.random.default_rng(0)

    traits = list(words.TRAITS)
    t_r, t_ok = ranks_of(v.traits)
    ph = words._phrases(words.CONTENT)
    assert ph is not None
    prompts, text = ph
    sims = v.siglip @ words._unit(text).T
    p_r, p_ok = ranks_of(sims - sims.mean(1, keepdims=True))
    taught = {}
    for w in words.list_words():
        s = words.scores(w["slug"])
        if s["p"]:
            taught[w["name"]] = np.array([s["p"][k] for k in v.keys]) >= 0.5

    rows = []
    for who in names:
        g = np.array(by[who])
        ta, tf = auc(t_r, t_ok, g), floor(t_r, t_ok, len(g), rng)
        pa_, pf = auc(p_r, p_ok, g), floor(p_r, p_ok, len(g), rng)
        top = [int(j) for j in np.argsort(-pa_)[:3] if pa_[j] - 0.5 > pf]
        share = {n: (float(m[g].mean()), float(m.mean())) for n, m in taught.items()}
        rows.append(
            {"who": who, "posts": g, "traits": ta, "floor": tf, "phrases": top, "words": share}
        )
        print(f"{who:<24}{len(g):>3}  " + ", ".join(prompts[j] for j in top), flush=True)

    # the pooled question: posts by anyone saved 3+ times, against posts by one-off creators
    again = np.array([i for g in by.values() if len(g) >= 3 for i in g])
    pooled, pooled_floor = auc(t_r, t_ok, again), floor(t_r, t_ok, len(again), rng)

    n = min(shown, len(rows))
    ht = 3.2 + n * 1.55 + 3.4
    fig, top_y = pa.figure(
        17,
        ht,
        1,
        "creators as buckets",
        "What each most-saved creator looks like, and what recurs across them",
        f"{len(names)} creators with {fewest}+ saved posts, {sum(len(by[a]) for a in names)} of "
        f"{len(v.keys)} posts; each read against every other saved post. Bars: how often the "
        "creator's post outranks another post on a trait (0.5 = no difference). Gray band: what "
        "the furthest trait reaches for made-up creators of the same size, 95th percentile.",
    )
    pa.use_house_font()
    bottom, strip = 0.035, 3.4 / ht
    row_h = (top_y - bottom - strip - 0.01) / n
    for i, row in enumerate(rows[:n]):
        y0 = top_y - (i + 1) * row_h
        ax = fig.add_axes((pa.MARGIN, y0 + 0.004, 0.40, row_h - 0.008))
        tiles = []
        for k in [v.keys[j] for j in row["posts"][:COVERS]]:
            f = words.CONTENT / "field" / "tiles" / f"{k}.jpg"
            if f.is_file():
                im = Image.open(f)
                tiles.append(
                    np.asarray(im.crop((0, 0, im.width // 2, im.height)).resize((120, 213)))
                )
        if tiles:
            ax.imshow(np.hstack(tiles))
        ax.set_xlim(0, COVERS * 120)
        ax.axis("off")
        bx = fig.add_axes((0.47, y0 + 0.012, 0.22, row_h - 0.024))
        bx.axvspan(-row["floor"], row["floor"], color=pa.DIM, alpha=0.7, lw=0)
        d = row["traits"] - 0.5
        colors = [pa.GOLD if abs(x) > row["floor"] else pa.MUTED for x in d]
        bx.barh(range(len(traits)), d, color=colors, height=0.62)
        bx.axvline(0, color=pa.FRAME, lw=0.8)
        bx.set_yticks(range(len(traits)), traits)
        bx.set_xlim(-0.5, 0.5)
        bx.set_xticks([-0.5, 0, 0.5], ["less", "", "more"] if i == n - 1 else ["", "", ""])
        bx.invert_yaxis()
        pa.style_axes(bx)
        bx.tick_params(labelsize=7.5)
        fig.text(0.72, y0 + row_h * 0.78, f"@{row['who']}", color=pa.TEXT, fontsize=11)
        fig.text(
            0.72 + 0.20, y0 + row_h * 0.78, f"{len(row['posts'])} saved", color=pa.MUTED, fontsize=9
        )
        said = "; ".join(prompts[j] for j in row["phrases"]) or "no phrase clears the floor"
        fig.text(0.72, y0 + row_h * 0.54, said[:72], color=pa.CYAN, fontsize=8.5)
        lifts = sorted(row["words"].items(), key=lambda t: -(t[1][0] - t[1][1]))[:3]
        line = ",  ".join(f"{nm} {a:.0%} (all {b:.0%})" for nm, (a, b) in lifts if a - b > 0.1)
        fig.text(
            0.72,
            y0 + row_h * 0.30,
            line or "no taught word leans to them",
            color=pa.MUTED,
            fontsize=8.5,
        )

    # what recurs: every creator as a dot per trait, the pooled repeat-creator posts as a bar
    ax = fig.add_axes((pa.MARGIN + 0.05, bottom + 0.01, 1 - 2 * pa.MARGIN - 0.07, strip - 0.045))
    med_floor = float(np.median([r["floor"] for r in rows]))
    ax.axhspan(
        -med_floor, med_floor, color=pa.DIM, alpha=0.7, lw=0, label="made-up creators (95th pct)"
    )
    for j in range(len(traits)):
        d = np.array([r["traits"][j] - 0.5 for r in rows])
        x = j + rng.uniform(-0.22, 0.22, len(d))
        ax.scatter(
            x, d, s=[10 + 5 * len(r["posts"]) for r in rows], color=pa.GOLD, alpha=0.75, lw=0
        )
        ax.plot([j - 0.3, j + 0.3], [pooled[j] - 0.5] * 2, color=pa.CYAN, lw=2.2)
    ax.plot(
        [],
        [],
        color=pa.CYAN,
        lw=2.2,
        label="all posts by creators saved 3+ times, against one-off creators",
    )
    ax.scatter([], [], color=pa.GOLD, label="one creator (size = posts saved)")
    ax.axhline(0, color=pa.FRAME, lw=0.8)
    ax.set_xticks(range(len(traits)), [words.TRAITS[t] for t in traits])
    ax.set_ylim(-0.5, 0.5)
    ax.set_yticks([-0.5, 0, 0.5], ["less", "same", "more"])
    pa.style_axes(ax)
    pa.panel_title(
        ax, "What recurs: each creator on each trait, against the rest of the saves", 110
    )
    leg = ax.legend(loc="upper right", fontsize=8, frameon=False, ncol=3)
    for t in leg.get_texts():
        t.set_color(pa.MUTED)
    clear = [traits[j] for j in range(len(traits)) if abs(pooled[j] - 0.5) > pooled_floor]
    pa.verdict(
        fig, f"repeat creators differ from one-offs on: {', '.join(clear) or 'nothing measured'}"
    )
    OUT.mkdir(parents=True, exist_ok=True)
    out = OUT / "creators.png"
    fig.savefig(out, dpi=pa.DPI, facecolor=pa.BG)
    print(f"wrote {out}")
    print(
        "pooled",
        {t: round(float(pooled[j]), 3) for j, t in enumerate(traits)},
        "floor",
        round(pooled_floor, 3),
    )
    (OUT / "creators.json").write_text(
        json.dumps(
            [
                {
                    "who": r["who"],
                    "saved": len(r["posts"]),
                    "traits": {t: round(float(r["traits"][j]), 3) for j, t in enumerate(traits)},
                    "floor": round(r["floor"], 3),
                    "phrases": [prompts[j] for j in r["phrases"]],
                    "words": {k: [round(a, 3), round(b, 3)] for k, (a, b) in r["words"].items()},
                }
                for r in rows
            ],
            indent=1,
        )
    )


if __name__ == "__main__":
    main()

"""Section 77 figures: what the first pairs sitting can and cannot say.

uv run python scripts/e77_pairs.py                         # the measurement
uv run --group figures python scripts/plot_pairs.py        # these four figures
"""

from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.lines import Line2D
from matplotlib.patches import Rectangle
from scipy.stats import binom

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import plot_word_eyes as pw
from plot_assets import (
    BG,
    BLUE,
    CYAN,
    DIM,
    FRAME,
    GOLD,
    MUTED,
    PANEL,
    PURPLE,
    RED,
    TEXT,
    figure,
    panel_title,
    style_axes,
    verdict,
)

REPL = Path.home() / ".ytk" / "replications" / "77-pairs"
OUTDIR = Path(__file__).resolve().parents[1] / "docs" / "assets" / "77-pairs"
pw.OUTDIR = OUTDIR
EYE = {"pictures": PURPLE, "text": TEXT}


def load():
    meta = json.loads((REPL / "results.json").read_text())
    z = np.load(REPL / "results.npz")
    trials = json.loads((REPL / "pairs.json").read_text())
    return meta, z, trials


def rows_axis(ax, names):
    ys = np.arange(len(names))[::-1]
    ax.set_yticks(ys)
    ax.set_yticklabels(names, color=TEXT, fontsize=12)
    ax.tick_params(axis="y", length=0, pad=10)
    for y in ys:
        ax.axhline(y, color="#15151a", lw=0.8, zorder=0)
    ax.set_ylim(-0.7, len(names) - 0.3)
    return ys


def eye_marks(ax, y, x, lo, hi, m, dy):
    c = EYE[m]
    ax.plot([lo, hi], [y + dy, y + dy], color=c, lw=1.5, alpha=0.9, zorder=3)
    if m == "text":
        ax.scatter(x, y + dy, s=90, marker="D", facecolor=PANEL, edgecolor=TEXT, lw=1.8, zorder=5)
    else:
        ax.scatter(x, y + dy, s=80, color=c, edgecolor=PANEL, lw=1.6, zorder=5)


def fig01(meta, z):
    ws = sorted(meta["words"], key=lambda w: -w["pictures"]["verdict_auc"])
    names = [w["name"] for w in ws]
    s = meta["sitting"]
    n = ws[0]["pictures"]["of"]
    fig, top = figure(
        16,
        10.8,
        1,
        "Section 77 · the first pairs sitting",
        "Refit without this sitting, the artsy word tells the kept posts from the rest; "
        "no word tells which of two on one subject is kept",
        f"December 7 sitting: {s['first_showings']} pairs shown once ({s['choices']['left']} left, "
        f"{s['choices']['right']} right, {s['choices']['both']} both, {s['choices']['neither']} neither) · "
        "every word refit with all of the sitting's posts removed from its answers "
        f"(C={meta['C']}, section 76's fit) · purple: the four picture eyes averaged; diamond: text · "
        f"left: {s['liked_posts']} kept posts (both sides of a both, the winner of a pick) against "
        f"{s['not_posts']} not (both sides of a neither), whiskers 95% of pair resamples, grey "
        f"{meta['shuffles']:,} label shuffles · right: share of {n} picks where the kept post "
        f"ranks above the other, Wilson 95% · {pw.sha()}",
    )
    h = top - 0.145
    left = fig.add_axes((0.14, 0.135, 0.38, h))
    right = fig.add_axes((0.6, 0.135, 0.33, h))
    for ax in (left, right):
        style_axes(ax)
    ys = rows_axis(left, names)
    rows_axis(right, names)
    right.set_yticklabels([])
    for y, w in zip(ys, ws, strict=True):
        nl = z[f"{w['slug']}__pictures__null"]
        jit = (np.random.default_rng(y).random(len(nl)) - 0.5) * 0.34
        left.scatter(nl[::4], y + jit[::4], s=3, color=DIM, alpha=0.6, lw=0, zorder=1)
        left.plot([np.percentile(nl, 97.5)] * 2, [y - 0.24, y + 0.24], color=MUTED, lw=1.1)
        for m, dy in (("pictures", 0.1), ("text", -0.1)):
            r = w[m]
            eye_marks(left, y, r["verdict_auc"], *r["verdict_ci95"], m, dy)
            eye_marks(right, y, r["agree"] / r["of"], *r["agree_ci95"], m, dy)
    lo, hi = binom.ppf(0.025, n, 0.5) / n, binom.ppf(0.975, n, 0.5) / n
    right.add_patch(
        Rectangle((lo, -1), hi - lo, len(names) + 1, color=DIM, alpha=0.35, lw=0, zorder=0)
    )
    for ax in (left, right):
        ax.axvline(0.5, color=RED, lw=0.9, ls=(0, (4, 4)), alpha=0.7, zorder=0)
    left.set_xlim(0.15, 0.95)
    right.set_xlim(0.15, 0.95)
    left.set_xlabel("AUC, kept posts over not kept", fontsize=11)
    right.set_xlabel(
        f"share of the {n} picks where the word ranks the kept post higher", fontsize=11
    )
    panel_title(left, "Which posts are kept at all", 60)
    panel_title(right, "Which of two on one subject is kept", 60)
    pw.strip_legend(
        fig,
        [
            Line2D(
                [],
                [],
                marker="o",
                ls="",
                mfc=PURPLE,
                mec=PANEL,
                ms=9,
                label="the four picture eyes, averaged",
            ),
            Line2D([], [], marker="D", ls="", mfc=PANEL, mec=TEXT, mew=1.8, ms=8, label="text"),
            Line2D([], [], marker="o", ls="", mfc=DIM, mec=DIM, ms=4, label="shuffled labels"),
            Line2D([], [], color=MUTED, lw=1.1, label="97.5th percentile of shuffles"),
            Rectangle((0, 0), 1, 1, color=DIM, alpha=0.6, label=f"95% of a coin over {n} picks"),
        ],
        0.022,
        ncol=5,
    )
    clear = [
        w["name"]
        for w in ws
        if w["pictures"]["verdict_ci95"][0] > np.percentile(z[f"{w['slug']}__pictures__null"], 97.5)
    ]
    best = max(w["pictures"]["agree"] for w in ws)
    verdict(
        fig,
        f"kept against not: {', '.join(clear) or 'no word'} clears its shuffles; "
        f"within a pair: best {best} of {n}, inside a coin",
    )
    pw.save(fig, "01-kept-not-which.png")


def fig02(meta):
    s, a, reg = meta["sitting"], meta["arms"], meta["registered"]
    fig, top = figure(
        16,
        7.6,
        2,
        "Section 77 · what one sitting can detect",
        f"The test registered before the sitting got {reg['test_picks']} picks of the "
        f"{reg['declared_minimum_test_picks']} it required; a preference right 70% of the time "
        f"needs {meta['picks_needed_for_80pct_power']['0.7']} picks to be seen",
        f"Left: answers by arm, 45 pairs each (apart: the style model sees the two far apart; "
        f"control: no such gate), Fisher exact p = {meta['arm_test']['p']:.2f} on picks against ties · "
        f"middle: the registered fit (image-model differences, C=0.1, {reg['train_picks']} training "
        f"picks) on the held-out pairs, against a coin · right: chance a two-sided binomial test at "
        f"0.05 sees a preference of a given accuracy · repeats agreed {s['repeats_same']} of "
        f"{s['repeats']}",
    )
    h = top - 0.2
    ax1 = fig.add_axes((0.06, 0.15, 0.25, h))
    ax2 = fig.add_axes((0.38, 0.15, 0.22, h))
    ax3 = fig.add_axes((0.68, 0.15, 0.29, h))
    for ax in (ax1, ax2, ax3):
        style_axes(ax)
    order = [("left", GOLD), ("right", GOLD), ("both", CYAN), ("neither", MUTED)]
    for i, arm in enumerate(("apart", "control")):
        x0 = 0
        for c, col in order:
            v = a[arm][c]
            ax1.barh(
                i,
                v,
                left=x0,
                color=col,
                alpha=0.95 if c in ("left", "right") else 0.55,
                height=0.58,
                edgecolor=PANEL,
                lw=2,
            )
            ax1.text(
                x0 + v / 2,
                i,
                f"{v}",
                color=PANEL if c != "neither" else TEXT,
                ha="center",
                va="center",
                fontsize=11,
                fontweight="bold",
            )
            x0 += v
    ax1.set_yticks([0, 1])
    ax1.set_yticklabels(["apart", "control"], color=TEXT, fontsize=12)
    ax1.tick_params(axis="y", length=0)
    ax1.set_xlim(0, 45)
    ax1.invert_yaxis()
    ax1.set_xlabel("pairs", fontsize=11)
    panel_title(ax1, "Does a pair that looks different get picked?", 60)
    n, k = reg["test_picks"], reg["wins"]
    xs = np.arange(n + 1)
    ax2.bar(xs, binom.pmf(xs, n, 0.5), color=DIM, width=0.8, edgecolor=PANEL)
    ax2.bar([k], [binom.pmf(k, n, 0.5)], color=TEXT, width=0.8, edgecolor=PANEL)
    ax2.set_ylim(0, binom.pmf(n // 2, n, 0.5) * 1.22)
    ax2.text(k, binom.pmf(k, n, 0.5) + 0.012, f"{k} of {n}", color=TEXT, ha="center", fontsize=11)
    ax2.set_xlabel("held-out picks the fit got right", fontsize=11)
    ax2.set_ylabel("chance under a coin", fontsize=11)
    ax2.set_xticks(xs)
    panel_title(ax2, f"The registered test: {n} of the 8 picks it needed", 60)
    curve = meta["power_curve"]
    acc = np.array(curve["acc"])
    cols = {str(reg["test_picks"]): DIM, str(s["picks"]): MUTED, "60": BLUE, "120": PURPLE}
    for nn, ys in curve["by_n"].items():
        ax3.plot(
            acc, ys, color=cols[nn], lw=2.2 if nn in ("60", "120") else 1.6, label=f"{nn} picks"
        )
    ax3.axhline(0.8, color=RED, lw=0.9, ls=(0, (4, 4)))
    ax3.text(0.505, 0.815, "80% chance to see it", color=RED, fontsize=9.5, va="bottom")
    ax3.axvline(0.7, color=FRAME, lw=1)
    ax3.text(
        0.703, 0.04, "right 70% of the time", color=MUTED, fontsize=9.5, rotation=90, va="bottom"
    )
    ax3.set_xlim(0.5, 0.95)
    ax3.set_ylim(0, 1.02)
    ax3.set_xlabel("how often the true preference picks the kept post", fontsize=11)
    ax3.set_ylabel("chance the test sees it", fontsize=11)
    ax3.legend(loc="lower right", fontsize=10, facecolor=BG, edgecolor=FRAME, labelcolor=TEXT)
    panel_title(ax3, "What a sitting of a given size can see", 50)
    pw.strip_legend(
        fig,
        [
            Rectangle((0, 0), 1, 1, color=GOLD, label="picked a side"),
            Rectangle((0, 0), 1, 1, color=CYAN, alpha=0.55, label="both"),
            Rectangle((0, 0), 1, 1, color=MUTED, alpha=0.55, label="neither"),
            Rectangle((0, 0), 1, 1, color=DIM, label="a coin's chances"),
            Rectangle((0, 0), 1, 1, color=TEXT, label="the registered fit's result"),
        ],
        0.02,
        ncol=5,
    )
    need = meta["picks_needed_for_80pct_power"]
    rate = s["picks"] / s["first_showings"]
    verdict(
        fig,
        f"no verdict yet: next sitting needs ~{math.ceil(need['0.7'] / rate)} pairs "
        f"({need['0.7']} picks at {rate:.0%})",
    )
    pw.save(fig, "02-what-it-can-detect.png")


def fig03(meta):
    ms = meta["measures"]
    fig, top = figure(
        16,
        7.0,
        3,
        "Section 77 · the measures against the reasons",
        "The owner's typed reasons were about editing; cuts and movement lean that way, "
        "and neither leans more than a coin",
        "Each row: picks where the kept post and the other clearly differ on the measure (by half a "
        "standard deviation or more), and how often the kept one had more · grey band: 95% of a "
        "coin over the same number of picks · cuts and movement were added after the first twenty "
        "answers named editing, so they are not blind",
    )
    ax = fig.add_axes((0.24, 0.17, 0.62, top - 0.18))
    style_axes(ax)
    names = [f"{m['more_label']}  ({m['of']})" for m in ms]
    ys = rows_axis(ax, names)
    for y, m in zip(ys, ms, strict=True):
        lo, hi = binom.ppf(0.025, m["of"], 0.5) / m["of"], binom.ppf(0.975, m["of"], 0.5) / m["of"]
        ax.add_patch(Rectangle((lo, y - 0.28), hi - lo, 0.56, color=DIM, alpha=0.5, lw=0, zorder=1))
        ax.plot(m["ci95"], [y, y], color=TEXT, lw=1.5, zorder=3)
        p = m["more"] / m["of"]
        if m["added_after_reasons"]:
            ax.scatter(p, y, s=110, facecolor=PANEL, edgecolor=GOLD, lw=2, zorder=5)
        else:
            ax.scatter(p, y, s=90, color=GOLD, edgecolor=PANEL, lw=1.6, zorder=5)
        ax.text(
            1.02,
            y,
            f"{m['more']} of {m['of']}",
            transform=ax.get_yaxis_transform(),
            color=MUTED,
            fontsize=10.5,
            va="center",
        )
    ax.axvline(0.5, color=RED, lw=0.9, ls=(0, (4, 4)))
    ax.set_xlim(0, 1)
    ax.set_xlabel("share of picks where the kept post had more", fontsize=11)
    panel_title(ax, "The readout's measures, picks only", 60)
    pw.strip_legend(
        fig,
        [
            Line2D(
                [],
                [],
                marker="o",
                ls="",
                mfc=GOLD,
                mec=PANEL,
                ms=9,
                label="measure fixed before the sitting",
            ),
            Line2D(
                [],
                [],
                marker="o",
                ls="",
                mfc=PANEL,
                mec=GOLD,
                mew=2,
                ms=9,
                label="added after the typed reasons",
            ),
            Line2D([], [], color=TEXT, lw=1.5, label="Wilson 95%"),
            Rectangle((0, 0), 1, 1, color=DIM, alpha=0.6, label="95% of a coin"),
        ],
        0.03,
    )
    verdict(fig, "no measure separates kept from passed over")
    pw.save(fig, "03-measures.png")


def fig04(meta, z, trials):
    art = next(w for w in meta["words"] if w["slug"] == "artsy")
    p = z["artsy__pictures__pct"]
    picks = [t for t in trials if t["choice"] in ("left", "right") and len(t["at"]) == 2]
    flip = {"left": "right", "right": "left"}
    gap = lambda t: p[t["at"][t[t["choice"]]]] - p[t["at"][t[flip[t["choice"]]]]]
    agree = sorted(picks, key=lambda t: -gap(t))[:4]
    disagree = sorted(picks, key=gap)[:4]
    W, H = 16.0, 10.3
    fig, top = figure(
        W,
        H,
        4,
        "Section 77 · the picks, seen",
        "Where the artsy word agreed with the pick most, and where it disagreed most",
        "Each pair: the two posts as shown, the kept one framed in gold · bars: each post's place "
        "among all posts by the artsy word refit without this sitting (the four picture eyes averaged) "
        f"· the word agreed with {art['pictures']['agree']} of {art['pictures']['of']} picks",
    )
    tw = (W - 2 * 0.56 - 3 * 0.5 - 4 * 0.12) / 8
    th = tw * 16 / 9
    y_in = (1 - top) * H - 0.45
    for band, (cap, sel) in enumerate(
        (("the word agreed most", agree), ("the word disagreed most", disagree))
    ):
        fig.text(
            0.56 / W,
            1 - (y_in + 0.3) / H,
            f"artsy: {cap}",
            color=TEXT,
            fontsize=13.5,
            va="baseline",
        )
        ty = y_in + 0.48
        for i, t in enumerate(sel):
            for j, side in enumerate(("left", "right")):
                k = t[side]
                x = 0.56 + i * (2 * tw + 0.12 + 0.5) + j * (tw + 0.12)
                ax = fig.add_axes((x / W, 1 - (ty + th) / H, tw / W, th / H))
                posts = {k: {"cover": pw_cover(k)}}
                ax.imshow(pw.tile(k, posts), aspect="auto")
                ax.set_xticks([])
                ax.set_yticks([])
                kept = t["choice"] == side
                for sp in ax.spines.values():
                    sp.set_color(GOLD if kept else FRAME)
                    sp.set_linewidth(3.2 if kept else 1)
                ax._is_colorbar = True
                v = p[t["at"][k]]
                bx = fig.add_axes((x / W, 1 - (ty + th + 0.18) / H, tw / W, 0.08 / H))
                bx.barh([0], [1], color="#1a1a20", height=1)
                bx.barh([0], [v], color=PURPLE, height=1)
                bx.set_xlim(0, 1)
                bx.axis("off")
                bx._is_colorbar = True
                fig.text(
                    x / W,
                    1 - (ty + th + 0.42) / H,
                    ("kept" if kept else "passed over") + f" · {v:.2f}",
                    color=GOLD if kept else MUTED,
                    fontsize=9.5,
                    va="top",
                )
        y_in = ty + th + 0.8
    pw.strip_legend(
        fig,
        [
            Rectangle((0, 0), 1, 1, facecolor=PANEL, edgecolor=GOLD, lw=2.5, label="the kept post"),
            Rectangle(
                (0, 0), 1, 1, color=PURPLE, label="place by the artsy word (1 = top of the archive)"
            ),
        ],
        0.012,
        ncol=2,
    )
    verdict(fig, "read the frames: what separates the kept one is not the word")
    pw.save(fig, "04-picks-seen.png")


def pw_cover(key: str) -> str:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import e76_word_eyes

    return e76_word_eyes.cover(key)


def main() -> None:
    meta, z, trials = load()
    OUTDIR.mkdir(parents=True, exist_ok=True)
    fig01(meta, z)
    fig02(meta)
    fig03(meta)
    fig04(meta, z, trials)
    plt.close("all")


if __name__ == "__main__":
    main()

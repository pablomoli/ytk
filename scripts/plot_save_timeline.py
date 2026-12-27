"""Section 74 figures: the saved backlog as a time series.

    uv run python scripts/plot_save_timeline.py     # into docs/assets/74-save-timeline/

Instagram rows carry the day the post was sent to the capture thread (`shared_at`), a real
save date. TikTok rows do not: their `shared_at` is the day the hub pulled favorites, and
there were two pulls, July 19 and December 4. The December pull is the favorites added in
between, which the creators' upload dates confirm (447 of 504 uploaded after July 19).

01  Instagram week by week: how many saves, and how the theme mix moved (content read
    from September 18 on; earlier posts are not downloaded yet)
02  what moved and what holds: TikTok before and after July 19, and Instagram against
    TikTok over the same months
"""

from __future__ import annotations

import datetime as dt
import json
import sys
from collections import Counter
from pathlib import Path
from typing import Any

import matplotlib
import matplotlib.dates
import matplotlib.ticker

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.lines import Line2D
from matplotlib.patches import Patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT))
from content_pass import _is_any_post  # pyright: ignore[reportPrivateUsage]
from content_themes import SHELVES
from plot_assets import (
    BG,
    CYAN,
    DIM,
    GOLD,
    MARGIN,
    MUTED,
    RED,
    TEXT,
    TICK_SIZE,
    figure,
    frame_panels,
    panel_title,
    style_axes,
    verdict,
)

from ytk.fetch import cache_key
from ytk.ui import hub

CONTENT = Path.home() / ".ytk" / "content"
OUT = ROOT / "docs" / "assets" / "74-save-timeline"
DPI = 300
NAMES = [n for _, n in SHELVES]
READ_FROM = "2026-09-18"
TT_SPLIT = "2026-11-01"  # between the July and December favorites pulls
RNG = np.random.default_rng(0)


def posts() -> list[dict[str, Any]]:
    groups = json.loads((CONTENT / "themes.json").read_text())["groups"]
    of = {k: i for i, g in enumerate(groups) for k in g["keys"]}
    out = []
    for i in hub.queue_items():
        if i.source not in ("instagram", "tiktok") or not i.shared_at:
            continue
        if not _is_any_post(i.url):
            continue
        k = cache_key(i.url)
        out.append({"source": i.source, "day": i.shared_at[:10], "theme": of.get(k)})
    return out


def week(day: str) -> dt.date:
    d = dt.date.fromisoformat(day)
    return d - dt.timedelta(days=d.weekday())


def shift_null(a: list[int], b: list[int], n: int = 2000) -> np.ndarray:
    """95% band of share(b) - share(a) per theme when the batch labels are shuffled."""
    pool = np.array(a + b)
    diffs = np.empty((n, len(NAMES)))
    for r in range(n):
        p = RNG.permutation(pool)
        diffs[r] = np.bincount(p[len(a) :], minlength=len(NAMES)) / len(b) - np.bincount(
            p[: len(a)], minlength=len(NAMES)
        ) / len(a)
    return np.percentile(diffs, [2.5, 97.5], axis=0)


def share(xs: list[int]) -> np.ndarray:
    return np.bincount(xs, minlength=len(NAMES)) / len(xs)


def fig01(ps: list[dict[str, Any]]) -> None:
    ig = [p for p in ps if p["source"] == "instagram"]
    weeks = Counter(week(p["day"]) for p in ig if p["day"] >= "2026-03-01")
    read = [p for p in ig if p["day"] >= READ_FROM and p["theme"] is not None]
    # The first read week holds 11 posts; it joins the next so every point stands on ~60+.
    wk_of = lambda p: max(week(p["day"]), week("2026-09-22"))
    rw = sorted({wk_of(p) for p in read})
    by = {w: [p["theme"] for p in read if wk_of(p) == w] for w in rw}
    pooled = [p["theme"] for p in read]
    top = [k for k, _ in Counter(pooled).most_common(6)]

    fig, top_y = figure(
        16,
        13,
        1,
        "Save timeline",
        "Instagram saves, week by week, and what they were about",
        f"{len(ig):,} Instagram saves dated by the day each was sent to the capture thread. "
        f"Theme mix from {len(read):,} posts read by content (speech, frames, on-screen text), "
        f"September 18 to December 5; posts before that are not downloaded yet.",
    )
    gs = fig.add_gridspec(
        2, 1, left=MARGIN + 0.04, right=1 - MARGIN, bottom=MARGIN + 0.03, top=top_y,
        height_ratios=[1, 1.9], hspace=0.28,
    )  # fmt: skip
    ax = fig.add_subplot(gs[0])
    style_axes(ax)
    xs = sorted(weeks)
    ax.bar(xs, [weeks[w] for w in xs], width=5.5, color=GOLD)
    ax.axvspan(week("2026-09-22"), max(xs) + dt.timedelta(days=4), color=CYAN, alpha=0.10, lw=0)
    ax.set_ylabel("saves per week")
    ax.xaxis.set_major_formatter(matplotlib.dates.DateFormatter("%b"))
    ax.set_xlim(min(xs) - dt.timedelta(days=4), max(xs) + dt.timedelta(days=4))
    ax.legend(
        handles=[
            Patch(color=GOLD, label="Instagram saves"),
            Patch(color=CYAN, alpha=0.25, label="weeks read by content (below)"),
        ],
        loc="upper left", frameon=False, labelcolor=TEXT, fontsize=TICK_SIZE,
    )  # fmt: skip
    panel_title(ax, "How many posts you saved each week, March to December", 90)

    sub = gs[1].subgridspec(2, 3, hspace=0.42, wspace=0.12)
    base = share(pooled)
    for j, k in enumerate(top):
        a = fig.add_subplot(sub[j // 3, j % 3])
        style_axes(a)
        lo, hi = [], []
        for w in rw:
            n = len(by[w])
            draws = RNG.binomial(n, base[k], 4000) / n
            lo.append(np.percentile(draws, 2.5))
            hi.append(np.percentile(draws, 97.5))
        a.fill_between(rw, lo, hi, color=DIM, lw=0, step="mid")
        obs = [by[w].count(k) / len(by[w]) for w in rw]
        out = [o < lo_ or o > hi_ for o, lo_, hi_ in zip(obs, lo, hi, strict=True)]
        a.plot(rw, obs, color=GOLD, lw=2)
        a.scatter(rw, obs, color=[RED if o else GOLD for o in out], s=26, zorder=3)
        a.set_ylim(0, max(max(obs), max(hi)) * 1.15)
        a.yaxis.set_major_locator(matplotlib.ticker.MaxNLocator(5, steps=[1, 2, 5, 10]))
        a.yaxis.set_major_formatter(lambda v, _: f"{v:.0%}")
        a.tick_params(axis="x", labelrotation=0)
        a.xaxis.set_major_formatter(matplotlib.dates.DateFormatter("%b %-d"))
        a.xaxis.set_major_locator(matplotlib.dates.WeekdayLocator(interval=3))
        panel_title(a, NAMES[k], 40)
        if j == 0:
            a.legend(
                handles=[
                    Line2D([], [], color=GOLD, lw=2, marker="o", label="share of that week's saves"),
                    Line2D([], [], color=RED, ls="", marker="o", label="outside chance"),
                    Patch(color=DIM, label="95% if the mix never changed"),
                ],
                loc="upper left", frameon=False, labelcolor=TEXT, fontsize=TICK_SIZE - 0.5,
            )  # fmt: skip
    verdict(
        fig,
        "3D and visual tools climbed to ~40% of Instagram saves in November as AI and code fell",
    )
    frame_panels(fig)
    fig.savefig(OUT / "01-instagram-weeks.png", dpi=DPI, facecolor=BG)
    plt.close(fig)


def dumbbell(
    ax,
    a: np.ndarray,
    b: np.ndarray,
    band: np.ndarray,
    order: list[int],
    labels: tuple[str, str],
    colors: tuple[str, str],
    legend_at: str,
    step: float,
) -> None:
    y = np.arange(len(order))[::-1]
    for yi, k in zip(y, order, strict=True):
        ax.barh(yi, band[1, k] - band[0, k], left=a[k] + band[0, k], height=0.62, color=DIM, lw=0)
        ax.plot([a[k], b[k]], [yi, yi], color=MUTED, lw=1.2, zorder=2)
    ax.scatter(a[order], y, color=colors[0], s=34, zorder=3, label=labels[0])
    ax.scatter(b[order], y, color=colors[1], s=34, zorder=3, label=labels[1])
    ax.set_yticks(y, [NAMES[k] for k in order], color=TEXT, fontsize=10)
    ax.xaxis.set_major_locator(matplotlib.ticker.MultipleLocator(step))
    ax.xaxis.set_major_formatter(lambda v, _: f"{v:.0%}")
    ax.set_ylim(-0.7, len(order) - 0.3)
    handles, labs = ax.get_legend_handles_labels()
    ax.legend(
        handles + [Patch(color=DIM, label="95% of where the second dot lands by chance")],
        labs + ["95% of where the second dot lands by chance"],
        loc=legend_at, frameon=False, labelcolor=TEXT, fontsize=TICK_SIZE,
    )  # fmt: skip


def fig02(ps: list[dict[str, Any]]) -> None:
    tt = [p for p in ps if p["source"] == "tiktok" and p["theme"] is not None]
    before = [p["theme"] for p in tt if p["day"] < TT_SPLIT]
    after = [p["theme"] for p in tt if p["day"] >= TT_SPLIT]
    ig = [
        p["theme"]
        for p in ps
        if p["source"] == "instagram" and p["theme"] is not None and p["day"] >= READ_FROM
    ]
    keep = [k for k in range(len(NAMES)) if NAMES[k] != "Caption only"]

    fig, top_y = figure(
        16,
        11,
        2,
        "Save timeline",
        "What moved on TikTok since July, and how Instagram and TikTok differ over the same months",
        f"TikTok: {len(before):,} favorites pulled by July 19 against {len(after):,} added between "
        f"July 19 and December 4. Same months: {len(ig):,} Instagram saves (September 18 on) against "
        f"those {len(after):,} TikToks. Bands: 2,000 shuffles of which batch each post came from.",
    )
    gs = fig.add_gridspec(
        1, 2, left=0.15, right=1 - MARGIN, bottom=MARGIN + 0.05, top=top_y, wspace=0.62,
    )  # fmt: skip
    a, b = share(before), share(after)
    band = shift_null(before, after)
    order = sorted(keep, key=lambda k: -(b[k] - a[k]))
    ax = fig.add_subplot(gs[0])
    style_axes(ax)
    dumbbell(
        ax,
        a,
        b,
        band,
        order,
        ("by July 19", "July 19 to December 4"),
        (MUTED, GOLD),
        "center right",
        0.04,
    )
    ax.set_xlabel("share of TikTok saves")
    panel_title(ax, "TikTok: what you favorited before and after July 19", 52)

    i_, t_ = share(after), share(ig)
    band2 = shift_null(after, ig)
    order2 = sorted(keep, key=lambda k: -(t_[k] - i_[k]))
    ax = fig.add_subplot(gs[1])
    style_axes(ax)
    dumbbell(
        ax,
        i_,
        t_,
        band2,
        order2,
        ("TikTok, July to December", "Instagram, September to December"),
        (CYAN, GOLD),
        "lower right",
        0.05,
    )
    ax.set_xlabel("share of saves")
    panel_title(ax, "Same months, two apps: Instagram against TikTok", 52)

    verdict(
        fig,
        "TikTok skits fell 14% to 5% and trading rose; Instagram stays 3D and code, TikTok cooking and money",
    )
    frame_panels(fig)
    fig.savefig(OUT / "02-what-moved.png", dpi=DPI, facecolor=BG)
    plt.close(fig)


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    ps = posts()
    fig01(ps)
    fig02(ps)
    print(f"wrote {OUT}")


if __name__ == "__main__":
    main()

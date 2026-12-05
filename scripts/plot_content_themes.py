"""Section 73 figures: the themes in 3,545 saved posts, read by content.

    uv run python scripts/content_themes.py --k 24      # writes ~/.ytk/content/themes.json
    uv run python scripts/plot_content_themes.py        # figures into docs/assets/73-content-themes/

01  the groups: size, how tight each is against random groups of the same size,
    and which signals each group's posts carry (speech, on-screen text, frames)
02  the map: every post placed by UMAP of the same vectors, tinted by closeness to its group
03-04  the frames: what the posts nearest each group's center actually show
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.lines import Line2D
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
from plot_assets import (
    BG,
    BLUE,
    CYAN,
    DIM,
    DPI,
    GOLD,
    MARGIN,
    MUTED,
    PANEL,
    TEXT,
    TICK_SIZE,
    figure,
    frame_panels,
    panel_title,
    punch,
    ramp_legend,
    saturated_magma,
    style_axes,
    verdict,
)

CONTENT = Path.home() / ".ytk" / "content"
OUT = Path(__file__).resolve().parents[1] / "docs" / "assets" / "73-content-themes"

# Names read off each group's nearest posts and its over-represented words, in the
# size order content_themes.py writes at k=24; the sizes pin the match.
NAMES = [
    (587, "3D and visual tools"),
    (474, "AI and code"),
    (338, "Relationship skits"),
    (277, "Boxing and fighting"),
    (265, "Cooking, meal prep"),
    (203, "Books, film, anime"),
    (187, "Self-help talks"),
    (169, "Hardware builds"),
    (149, "Math and ML explainers"),
    (117, "New York City"),
    (104, "Shopping, gift lists"),
    (96, "Music, DJ sets"),
    (93, "Interiors"),
    (87, "Science, the brain"),
    (85, "Games"),
    (75, "Caption only"),
    (72, "Trading"),
    (51, "Maps, surveying"),
    (30, "Free archives"),
    (28, "Cars"),
    (25, "Cardistry"),
    (19, "CS student life"),
    (11, "Type, shorthand"),
    (3, "Color palettes"),
]


def _json(p: Path) -> dict[str, Any]:
    return json.loads(p.read_text()) if p.exists() else {}


def signals(d: Path) -> tuple[bool, bool, bool]:
    """(speech, on-screen text, frames read) for one post."""
    tr = _json(d / "transcript.json")
    words = sum(len(s.get("text", "").split()) for s in tr.get("segments", []))
    fr = _json(d / "frames.json")
    read = bool(fr) and "raw" not in fr and bool(fr.get("frames"))
    text = read and any(len(str(f.get("text") or "").strip()) > 3 for f in fr["frames"])
    return words >= 8, text, read


def load() -> tuple[list[dict[str, Any]], dict[str, int], list[str], np.ndarray]:
    themes = json.loads((CONTENT / "themes.json").read_text())
    groups = themes["groups"]
    assert [g["size"] for g in groups] == [n for n, _ in NAMES], "rerun content_themes.py --k 24"
    keys = sorted(p.parent.name for p in CONTENT.glob("*/vectors.npz"))
    x = np.stack([np.load(CONTENT / k / "vectors.npz")["content"] for k in keys]).astype(float)
    x -= x.mean(0)
    x /= np.linalg.norm(x, axis=1, keepdims=True)
    of = {k: gi for gi, g in enumerate(groups) for k in g["keys"]}
    return groups, of, keys, x


def fig01(groups, of, keys, x) -> None:
    rng = np.random.default_rng(0)
    pos = {k: i for i, k in enumerate(keys)}
    n = len(groups)
    sig = {k: signals(CONTENT / k) for k in keys}
    fig, top = figure(
        16,
        11.5,
        1,
        "Content themes",
        "3,545 saved posts fall into 24 groups by what they show and say",
        f"{len(keys)} posts with content vectors (speech + frame descriptions + on-screen text, "
        "caption last). Mean-centered cosine, average linkage, cut at 24. Coherence = length of "
        "the group's mean unit vector; the grey band is 200 random groups of the same size.",
    )
    gs = fig.add_gridspec(
        1,
        3,
        left=0.17,
        right=1 - MARGIN,
        bottom=MARGIN + 0.05,
        top=top,
        wspace=0.08,
        width_ratios=[1.2, 1, 1],
    )
    y = np.arange(n)[::-1]
    labels = [f"{name}" for _, name in NAMES]

    ax = fig.add_subplot(gs[0])
    style_axes(ax)
    sizes = [g["size"] for g in groups]
    ax.barh(y, sizes, color=GOLD, height=0.7)
    for yi, s in zip(y, sizes, strict=True):
        ax.text(s + 8, yi, str(s), color=MUTED, fontsize=TICK_SIZE, va="center")
    ax.set_yticks(y, labels, color=TEXT, fontsize=10.5)
    ax.set_xlim(0, max(sizes) * 1.12)
    ax.set_ylim(-0.7, n - 0.3)
    ax.set_xlabel("posts")
    panel_title(ax, "How many posts each group holds")

    ax = fig.add_subplot(gs[1], sharey=ax)
    style_axes(ax)
    obs, lo, hi = [], [], []
    for g in groups:
        idx = [pos[k] for k in g["keys"]]
        obs.append(np.linalg.norm(x[idx].mean(0)))
        null = [
            np.linalg.norm(x[rng.choice(len(keys), len(idx), replace=False)].mean(0))
            for _ in range(200)
        ]
        lo.append(np.percentile(null, 2.5))
        hi.append(np.percentile(null, 97.5))
    ax.barh(y, np.array(hi) - np.array(lo), left=lo, color=DIM, height=0.6)
    ax.scatter(obs, y, color=GOLD, s=46, zorder=3)
    ax.set_xlim(0, max(obs) * 1.08)
    ax.tick_params(labelleft=False)
    ax.set_xlabel("coherence (length of the mean direction)")
    ax.legend(
        handles=[
            Line2D([], [], marker="o", ls="", color=GOLD, label="the group"),
            Line2D([], [], lw=8, color=DIM, label="random groups, same size (95%)"),
        ],
        loc="upper right",
        frameon=False,
        labelcolor=TEXT,
        fontsize=TICK_SIZE,
    )
    panel_title(ax, "How tight each group is, against chance")

    ax = fig.add_subplot(gs[2], sharey=ax)
    style_axes(ax)
    cols = [(GOLD, "speech (8+ words)"), (CYAN, "on-screen text"), (BLUE, "frames read")]
    for j, (c, lab) in enumerate(cols):
        frac = [np.mean([sig[k][j] for k in g["keys"]]) for g in groups]
        ax.scatter(frac, y + (j - 1) * 0.22, color=c, s=30, label=lab, zorder=3)
    for yi in y:
        ax.axhline(yi, color=DIM, lw=0.5, zorder=1)
    ax.set_xlim(-0.03, 1.03)
    ax.tick_params(labelleft=False)
    ax.set_xlabel("share of the group's posts")
    ax.legend(loc="lower left", frameon=False, labelcolor=TEXT, fontsize=TICK_SIZE)
    panel_title(ax, "What each group's posts carry")

    verdict(fig, "all 24 sit far outside chance; caption-only is tight because it is empty")
    frame_panels(fig)
    fig.savefig(OUT / "01-groups.png", dpi=DPI, facecolor=BG)
    plt.close(fig)


def fig02(groups, of, keys, x) -> None:
    import umap

    xy = umap.UMAP(n_neighbors=30, min_dist=0.15, metric="cosine", random_state=0).fit_transform(x)
    cen = np.stack(
        [x[[i for i, k in enumerate(keys) if of[k] == gi]].mean(0) for gi in range(len(groups))]
    )
    lab = np.array([of[k] for k in keys])
    close = np.einsum("ij,ij->i", x, cen[lab] / np.linalg.norm(cen[lab], axis=1, keepdims=True))
    t = (close - close.min()) / (close.max() - close.min())
    cmap = saturated_magma()
    fig, top = figure(
        14,
        14.5,
        2,
        "Content themes",
        "Cooking, boxing and trading stand apart; the rest is one continent with neighborhoods",
        "UMAP (cosine, 30 neighbors, min_dist 0.15, seed 0) of the mean-centered content vectors. "
        "Tint = cosine to the post's own group center; each name sits on its group's core (the closest fifth).",
    )
    ax = fig.add_axes((MARGIN + 0.014, MARGIN + 0.014, 1 - 2 * MARGIN - 0.028, top - MARGIN - 0.03))
    ax.set_facecolor(PANEL)
    ax.set_xticks([])
    ax.set_yticks([])
    order = np.argsort(t)
    ax.scatter(xy[order, 0], xy[order, 1], c=punch(t[order]), cmap=cmap, s=9, lw=0, alpha=0.9)
    span = xy.max(0) - xy.min(0)
    spots = []
    for gi in range(len(NAMES)):
        m = np.flatnonzero(lab == gi)
        core = m[close[m] >= np.quantile(close[m], 0.8)]
        spots.append(np.median(xy[core], axis=0))
    spots = np.array(spots)
    # Push overlapping names apart vertically; widths are rough, in data units.
    wide = np.array([len(name) * 0.0075 * span[0] for _, name in NAMES])
    tall = 0.024 * span[1]
    for _ in range(200):
        moved = False
        for i in range(len(spots)):
            for j in range(i + 1, len(spots)):
                dx = abs(spots[i, 0] - spots[j, 0])
                dy = spots[i, 1] - spots[j, 1]
                if dx < (wide[i] + wide[j]) / 2 and abs(dy) < tall:
                    step = (tall - abs(dy)) / 2 + 1e-6
                    sgn = 1 if dy >= 0 else -1
                    spots[i, 1] += sgn * step
                    spots[j, 1] -= sgn * step
                    moved = True
        if not moved:
            break
    for (_, name), p in zip(NAMES, spots, strict=True):
        ax.text(
            p[0],
            p[1],
            name,
            color=TEXT,
            fontsize=11,
            ha="center",
            va="center",
            bbox={"facecolor": BG, "edgecolor": "none", "alpha": 0.65, "pad": 1.5},
        )
    pad = 0.04 * (xy.max(0) - xy.min(0))
    ax.set_xlim(xy[:, 0].min() - pad[0], xy[:, 0].max() + pad[0])
    ax.set_ylim(xy[:, 1].min() - pad[1], xy[:, 1].max() + pad[1])
    panel_title(ax, "Each dot is one post")
    ramp_legend(ax, cmap, "closeness to its group's center", "edge of the group", "core", room=0.08)
    verdict(fig, "three islands; the other groups share borders")
    frame_panels(fig)
    fig.savefig(OUT / "02-map.png", dpi=DPI, facecolor=BG)
    plt.close(fig)


def _thumb(d: Path, w: int = 270, h: int = 480) -> np.ndarray | None:
    """The middle prepared frame, fitted into a 9:16 cell (most posts are portrait)."""
    frames = sorted((d / "frames").glob("*"), key=lambda p: p.name)
    frames = [f for f in frames if f.suffix.lower() in {".jpg", ".jpeg", ".webp", ".png"}]
    if not frames:
        return None
    im = Image.open(frames[len(frames) // 2]).convert("RGB")
    im.thumbnail((w, h))
    canvas = Image.new("RGB", (w, h), (0, 0, 0))
    canvas.paste(im, ((w - im.width) // 2, (h - im.height) // 2))
    return np.asarray(canvas)


def _nearest(gi: int, groups, keys, x) -> list[str]:
    pos = {k: i for i, k in enumerate(keys)}
    idx = [pos[k] for k in groups[gi]["keys"]]
    c = x[idx].mean(0)
    return [groups[gi]["keys"][j] for j in np.argsort(-(x[idx] @ c)).tolist()]


def frame_sheet(number: int, rows: list[int], groups, keys, x) -> None:
    per = 8
    cell_w = 1.62
    fig, top = figure(
        2.6 + per * cell_w,
        2.15 + len(rows) * cell_w * 16 / 9,
        number,
        "Content themes",
        "What the posts nearest each group's center actually show"
        + (" (continued)" if number > 3 else ""),
        f"The {per} posts closest to each group's center, groups {rows[0] + 1}-{rows[-1] + 1} by size "
        "(Caption only has no frames to show); "
        "the middle prepared frame of each post, fitted into its cell. Captions never chose these.",
    )
    gs = fig.add_gridspec(
        len(rows),
        per,
        left=2.6 / (2.6 + per * cell_w),
        right=1 - MARGIN,
        bottom=MARGIN,
        top=top + 0.01,
        hspace=0.04,
        wspace=0.04,
    )
    for r, gi in enumerate(rows):
        shown = 0
        for k in _nearest(gi, groups, keys, x):
            if shown == per:
                break
            img = _thumb(CONTENT / k)
            if img is None:
                continue
            ax = fig.add_subplot(gs[r, shown])
            ax.imshow(img)
            ax.set_xticks([])
            ax.set_yticks([])
            for sp in ax.spines.values():
                sp.set_color(DIM)
            if shown == 0:
                ax.set_ylabel(
                    f"{NAMES[gi][1]}\n{NAMES[gi][0]} posts",
                    rotation=0,
                    ha="right",
                    va="center",
                    color=TEXT,
                    fontsize=12,
                    labelpad=12,
                )
            shown += 1
    fig.legend(
        handles=[
            Line2D([], [], lw=6, color=DIM, label="one cell = one post, nearest the center at left")
        ],
        loc="upper right",
        bbox_to_anchor=(1 - MARGIN, top + 0.035),
        frameon=False,
        labelcolor=MUTED,
        fontsize=TICK_SIZE,
    )
    verdict(fig, "each row reads as one subject: the frames agree with the names")
    fig.savefig(OUT / f"{number:02d}-frames.png", dpi=DPI, facecolor=BG)
    plt.close(fig)


def fig03(groups, of, keys, x) -> None:
    rows = [gi for gi, (_, name) in enumerate(NAMES) if name != "Caption only"][:16]
    frame_sheet(3, rows[:8], groups, keys, x)
    frame_sheet(4, rows[8:], groups, keys, x)


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    data = load()
    for f in (fig01, fig02, fig03):
        f(*data)
        print(f"{f.__name__} done", flush=True)


if __name__ == "__main__":
    main()

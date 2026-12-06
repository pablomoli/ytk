"""Section 75 figures: the saves seen through several image encoders, beside the text vector.

    uv run python scripts/plot_frame_views.py     # into docs/assets/75-frame-views/

Reads ~/.ytk/content/<key>/views/<model>.npz (frame_views_gpu.py) and the text content
vector beside it. A post's vector in each space is the mean of its frames, centered over
the collection. Whatever models have finished are drawn; the rest are left out.

01  does each image space just repeat the topic? each post colored by how many of its
    nearest posts it shares with the text space, against the share random neighbors give
02  same look, different subject: pairs the style encoder puts side by side that the text
    space keeps far apart, from picture frames only, never two posts by one creator
03  what the frames are: each frame named by its closest SigLIP 2 prompt (frame_kinds.json,
    vectors from frame_views_gpu.py --texts), by app

A frame is a picture unless its closest prompt is a person talking, a screen or a text card,
or it is blank. A first pass at pairs over all frames found mostly selfie videos, often one
creator filed under two topics: faces and screens dominate any look space until set aside.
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
from matplotlib.patches import Patch
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from content_themes import SHELVES
from plot_assets import (
    BG,
    CYAN,
    DIM,
    GOLD,
    MARGIN,
    MUTED,
    TEXT,
    TICK_SIZE,
    figure,
    frame_panels,
    panel_title,
    ramp_legend,
    saturated_magma,
    style_axes,
    verdict,
)

CONTENT = Path.home() / ".ytk" / "content"
OUT = ROOT / "docs" / "assets" / "75-frame-views"
DPI = 300
K = 15
NOT_PICTURE = {
    "a person talking to the camera in a selfie video",
    "a podcast or interview with people at microphones",
    "a screen recording of software or a code editor",
    "a screenshot of a website, app or social media post",
    "white or colored text on a plain background",
}
NAMES = [n for _, n in SHELVES]
# (file, key in the npz, label); first match of each label wins.
SPACES = [
    ("siglip2", "pooled", "SigLIP 2 giant (meaning)"),
    ("dinov3", "cls", "DINOv3 7B (structure)"),
    ("radio", "summary", "C-RADIOv4 (both teachers)"),
    ("csd", "style", "CSD (style)"),
]


def unit(x: np.ndarray) -> np.ndarray:
    return x / np.linalg.norm(x, axis=-1, keepdims=True).clip(1e-9)


def centered(x: np.ndarray) -> np.ndarray:
    return unit(unit(x) - unit(x).mean(0))


def load() -> dict[str, Any]:
    groups = json.loads((CONTENT / "themes.json").read_text())["groups"]
    shelf = {k: i for i, g in enumerate(groups) for k in g["keys"]}
    # A model counts once nearly every post has it: a run still going is left out.
    have = [f for f, _, _ in SPACES if len(list(CONTENT.glob(f"*/views/{f}.npz"))) > 3000]
    t = np.load(CONTENT / "siglip2_texts.npz")
    prompts, tvec = [str(p) for p in t["prompts"]], t["text"].astype(np.float32)
    keys, text, frames, views = [], [], [], {f: [] for f in have}
    kinds, author, source = [], [], []
    for d in sorted(CONTENT.glob("*/views")):
        post = d.parent
        if not (post / "vectors.npz").exists() or any(not (d / f"{f}.npz").exists() for f in have):
            continue
        keys.append(post.name)
        text.append(np.load(post / "vectors.npz")["content"])
        frames.append(json.loads((d / "images.json").read_text()))
        read = json.loads((post / "read.json").read_text()) if (post / "read.json").exists() else {}
        author.append(read.get("author") or post.name)
        source.append("TikTok" if "tiktok.com" in read.get("url", "") else "Instagram")
        sig = np.load(d / "siglip2.npz")["pooled"].astype(np.float32)
        kinds.append([prompts[i] for i in (unit(sig) @ tvec.T).argmax(1)])
        for f, k, _ in SPACES:
            if f in have:
                views[f].append(np.load(d / f"{f}.npz")[k].astype(np.float32))
    spaces = {"text": centered(np.stack(text).astype(np.float32))}
    for f in have:
        spaces[f] = centered(np.stack([unit(v).mean(0) for v in views[f]]))
    # "a black screen" also collects dark artwork; only flat pixels make a frame blank.
    for k, ks, fr in zip(keys, kinds, frames, strict=True):
        for i, kind in enumerate(ks):
            if kind == "a black screen" and np.asarray(image(k, fr[i]).convert("L")).std() < 6:
                ks[i] = "blank"
    return {
        "kinds": kinds,
        "author": author,
        "source": source,
        "keys": keys,
        "shelf": np.array([shelf.get(k, -1) for k in keys]),
        "frames": frames,
        "views": views,
        "spaces": spaces,
    }


def knn(x: np.ndarray, k: int = K) -> np.ndarray:
    s = x @ x.T
    np.fill_diagonal(s, -np.inf)
    return np.argsort(-s, axis=1)[:, :k]


def shared(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    return np.array([len(set(x) & set(y)) / a.shape[1] for x, y in zip(a, b, strict=True)])


def label(f: str) -> str:
    return (
        "Text (speech, descriptions, on-screen text)"
        if f == "text"
        else next(lab for g, _, lab in SPACES if g == f)
    )


def fig01(data: dict[str, Any]) -> None:
    import umap

    sp = data["spaces"]
    n = len(data["keys"])
    nn = {f: knn(x) for f, x in sp.items()}
    agree = {f: shared(nn[f], nn["text"]) for f in sp if f != "text"}
    chance = K / (n - 1)
    cmap = saturated_magma()
    names = [f for f in sp if f != "text"]
    fig, top = figure(
        17,
        6.6 + 4.2 * ((len(names) + 1) // 2 > 1),
        1,
        "Frame views",
        "Does each image space just repeat what the posts are about?",
        f"{n:,} posts; each image space is the mean of a post's frames and slides, centered. Color: the share of "
        f"a post's {K} nearest posts that are also among its {K} nearest by text. Random neighbors share {chance:.1%}.",
    )
    cols = len(names) + 1
    gs = fig.add_gridspec(
        2, cols, left=MARGIN, right=1 - MARGIN, bottom=MARGIN + 0.04, top=top,
        height_ratios=[2.3, 1], hspace=0.22, wspace=0.06,
    )  # fmt: skip
    for j, f in enumerate(["text", *names]):
        ax = fig.add_subplot(gs[0, j])
        style_axes(ax)
        xy = umap.UMAP(n_neighbors=K, min_dist=0.15, metric="cosine", random_state=0).fit_transform(
            sp[f]
        )
        c = np.full(n, 1.0) if f == "text" else agree[f]
        o = np.argsort(c)
        ax.scatter(xy[o, 0], xy[o, 1], c=c[o], cmap=cmap, vmin=0, vmax=0.6, s=3, lw=0)
        ax.set_xticks([])
        ax.set_yticks([])
        panel_title(ax, label(f), 34)
        if j == 1:
            ramp_legend(ax, cmap, "neighbors shared with text", "none", "60%")
    ax = fig.add_subplot(gs[1, :])
    style_axes(ax)
    bins = (np.arange(K + 2) - 0.5) / K
    for i, f in enumerate(names):
        h, _ = np.histogram(agree[f], bins=bins)
        ax.plot(
            bins[:-1] + 0.5 / K,
            h / n,
            color=cmap(0.35 + 0.6 * i / max(1, len(names) - 1)),
            lw=2,
            label=label(f),
        )
    ax.axvspan(0, chance * 3, color=DIM, lw=0, label="where random neighbors land")
    ax.set_xlim(-0.02, 1)
    ax.xaxis.set_major_formatter(lambda v, _: f"{v:.0%}")
    ax.yaxis.set_major_formatter(lambda v, _: f"{v:.0%}")
    ax.set_xlabel(f"share of a post's {K} nearest posts that the text space agrees on")
    ax.set_ylabel("share of posts")
    ax.legend(loc="upper right", frameon=False, labelcolor=TEXT, fontsize=TICK_SIZE)
    med = ", ".join(f"{label(f).split(' (')[0]} {np.median(agree[f]):.0%}" for f in names)
    panel_title(ax, f"How much each image space agrees with the text space (median: {med})", 120)
    verdict(fig, "Image spaces partly follow the topic; the style space follows it least")
    frame_panels(fig)
    fig.savefig(OUT / "01-agreement-with-text.png", dpi=DPI, facecolor=BG)
    plt.close(fig)
    (OUT / "01-agreement.json").write_text(
        json.dumps(
            {f: {"median": float(np.median(a)), "mean": float(a.mean())} for f, a in agree.items()}
            | {"chance": chance},
            indent=1,
        )
    )


def image(key: str, name: str) -> Image.Image:
    p = CONTENT / key / ("frames" if name.startswith("f-") else "") / name
    with Image.open(p) as im:
        im = im.convert("RGB")
    im.thumbnail((640, 640))
    return im


def picture(kind: str) -> bool:
    return kind not in NOT_PICTURE and kind != "blank"


def fig02(data: dict[str, Any], rows: int = 6, cols: int = 3) -> None:
    keys, shelf, author, kinds = data["keys"], data["shelf"], data["author"], data["kinds"]
    fv = data["views"]["csd"]
    # Posts at least half pictures; each is its picture frames only.
    elig = [i for i in range(len(keys)) if sum(map(picture, kinds[i])) * 2 >= len(kinds[i])]
    pics = {i: [j for j, k in enumerate(kinds[i]) if picture(k)] for i in elig}
    style = centered(np.stack([unit(fv[i][pics[i]]).mean(0) for i in elig]))
    text = data["spaces"]["text"][elig]
    s_style, s_text = style @ style.T, text @ text.T
    nn = knn(style, 5)
    mutual = [(a, b) for a in range(len(elig)) for b in nn[a] if a < b and a in nn[b]]
    ok = [
        (a, b) for a, b in mutual
        if author[elig[a]] != author[elig[b]] and shelf[elig[a]] != shelf[elig[b]] and s_text[a, b] < 0.05
    ]  # fmt: skip
    cand = sorted(((s_style[a, b] - s_text[a, b], a, b) for a, b in ok), reverse=True)
    used, pairs = set(), []
    for _, a, b in cand:
        if a in used or b in used:
            continue
        used |= {a, b}
        pairs.append((a, b))
        if len(pairs) == rows * cols:
            break
    fig, top = figure(
        17,
        19,
        2,
        "Frame views",
        "Same look, different subject: picture posts the style encoder pairs that the text keeps apart",
        f"{len(elig):,} of {len(keys):,} posts are at least half pictures (not a person talking, a screen, a text "
        f"card or blank), each read from its picture frames only. Of {len(mutual):,} pairs that are each other's 5 "
        f"nearest by CSD style, {len(ok):,} are by different creators, on different topic shelves and unrelated by "
        f"text (cosine under 0.05); the {len(pairs)} with the widest gap are shown, by their best-matching frames.",
    )
    gs = fig.add_gridspec(
        rows, cols, left=MARGIN, right=1 - MARGIN, bottom=MARGIN, top=top, hspace=0.32, wspace=0.08
    )
    for n, (a, b) in enumerate(pairs):
        i, j = elig[a], elig[b]
        pa, pb = pics[i], pics[j]
        fa, fb = unit(fv[i][pa]), unit(fv[j][pb])
        x, y = np.unravel_index(np.argmax(fa @ fb.T), (len(pa), len(pb)))
        cell = gs[n // cols, n % cols].subgridspec(1, 2, wspace=0.03)
        for c, (k, fr) in enumerate(((i, pa[x]), (j, pb[y]))):
            ax = fig.add_subplot(cell[c])
            ax.imshow(image(keys[k], data["frames"][k][fr]))
            ax.set_xticks([])
            ax.set_yticks([])
            for sp in ax.spines.values():
                sp.set_color(GOLD if c == 0 else MUTED)
            ax.set_title(
                NAMES[shelf[k]] if shelf[k] >= 0 else "unread",
                color=MUTED,
                fontsize=TICK_SIZE,
                pad=3,
            )
        fig.axes[-2].set_xlabel(
            f"style {s_style[a, b]:.2f}   topic {s_text[a, b]:+.2f}",
            color=TEXT,
            fontsize=TICK_SIZE,
            labelpad=3,
        )
    fig.legend(
        handles=[
            Line2D([], [], color=GOLD, lw=2, label="first post of a pair (title: its topic shelf)"),
            Line2D([], [], color=MUTED, lw=2, label="second post"),
            Patch(color=DIM, label="style / topic: centered cosine similarity in each space"),
        ],
        loc="lower center", ncol=3, frameon=False, labelcolor=TEXT, fontsize=TICK_SIZE,
        bbox_to_anchor=(0.5, 0.002),
    )  # fmt: skip
    verdict(
        fig,
        "Without faces and screens, style pairs repeat a few looks: glowing color on black, stark black and white, anime, warm wood, lush green",
    )
    fig.savefig(OUT / "02-same-look-different-subject.png", dpi=DPI, facecolor=BG)
    plt.close(fig)
    (OUT / "02-pairs.json").write_text(
        json.dumps([[keys[elig[a]], keys[elig[b]]] for a, b in pairs])
    )


def fig03(data: dict[str, Any]) -> None:
    from collections import Counter

    srcs = ["Instagram", "TikTok"]
    by = {
        s: Counter(
            k for ks, src in zip(data["kinds"], data["source"], strict=True) if src == s for k in ks
        )
        for s in srcs
    }
    tot = {s: sum(by[s].values()) for s in srcs}
    allk = Counter(k for ks in data["kinds"] for k in ks)
    order = [k for k, _ in allk.most_common()]
    fig, top = figure(
        13,
        10,
        3,
        "Frame views",
        "What the frames are: most are a person talking or a screen",
        f"{sum(tot.values()):,} frames and slides from {len(data['keys']):,} posts, each named by the closest of "
        f"{len(order) - 1} SigLIP 2 prompts; 'blank' is a dark frame whose pixels barely vary. Checked by eye on "
        "8 random frames per name: the person-talking, food, landscape, architecture, anime and fight rows are clean, "
        "'a black screen' is mostly dark artwork.",
    )
    ax = fig.add_axes((0.36, MARGIN + 0.05, 0.6, top - MARGIN - 0.07))
    style_axes(ax)
    y = np.arange(len(order))[::-1]
    h = 0.38
    for off, s, col in ((h / 2, "Instagram", GOLD), (-h / 2, "TikTok", CYAN)):
        ax.barh(
            y + off,
            [by[s][k] / tot[s] for k in order],
            height=h,
            color=col,
            label=f"{s} ({tot[s]:,} frames)",
        )
    for yi, k in zip(y, order, strict=True):
        if not picture(k):
            ax.axhspan(yi - 0.5, yi + 0.5, color=DIM, alpha=0.35, lw=0, zorder=0)
    ax.set_yticks(
        y, [k.removeprefix("a ").removeprefix("an ") for k in order], color=TEXT, fontsize=10
    )
    ax.xaxis.set_major_formatter(lambda v, _: f"{v:.0%}")
    ax.set_xlabel("share of that app's frames")
    ax.set_ylim(-0.7, len(order) - 0.3)
    handles, labs = ax.get_legend_handles_labels()
    ax.legend(
        handles + [Patch(color=DIM, alpha=0.6)], labs + ["not a picture: set aside in figure 02"],
        loc="lower right", frameon=False, labelcolor=TEXT, fontsize=TICK_SIZE,
    )  # fmt: skip
    share = sum(v for k, v in allk.items() if picture(k)) / sum(allk.values())
    verdict(
        fig,
        f"Only {share:.0%} of frames are pictures; the rest are people talking, screens, text and blanks",
    )
    frame_panels(fig)
    fig.savefig(OUT / "03-frame-kinds.png", dpi=DPI, facecolor=BG)
    plt.close(fig)


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    data = load()
    print(f"{len(data['keys'])} posts, spaces: {', '.join(data['spaces'])}", flush=True)
    fig03(data)
    fig02(data)
    fig01(data)
    print(f"wrote {OUT}")


if __name__ == "__main__":
    main()

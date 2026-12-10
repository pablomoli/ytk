"""Section 76 figures: which eye sees each taught word.

uv run python scripts/e76_word_eyes.py                       # the measurement
uv run --with matplotlib python scripts/plot_word_eyes.py    # these four figures
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.lines import Line2D
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from plot_assets import (
    BG,
    BLUE,
    CYAN,
    DIM,
    DPI,
    FRAME,
    GOLD,
    MUTED,
    PANEL,
    PURPLE,
    RED,
    TEXT,
    figure,
    frame_panels,
    panel_title,
    style_axes,
    verdict,
)

from ytk.ui.themes import CONTENT

REPL = Path.home() / ".ytk" / "replications" / "76-word-eyes"
OUTDIR = Path(__file__).resolve().parents[1] / "docs" / "assets" / "76-word-eyes"
EYES = ["siglip2", "radio", "dinov3", "csd"]
COLOR = {"text": TEXT, "siglip2": BLUE, "radio": PURPLE, "dinov3": CYAN, "csd": GOLD}
LABEL = {
    "text": "text: speech, caption, frame descriptions",
    "siglip2": "SigLIP 2: what is shown",
    "radio": "C-RADIOv4: shown and structure",
    "dinov3": "DINOv3: structure",
    "csd": "CSD: style only",
}
DODGE = {"siglip2": 0.12, "radio": 0.04, "dinov3": -0.04, "csd": -0.12}
SHORT = {"text": "text", "siglip2": "SigLIP 2", "radio": "RADIO", "dinov3": "DINOv3", "csd": "CSD"}


def load():
    meta = json.loads((REPL / "results.json").read_text())
    z = np.load(REPL / "results.npz")
    posts = json.loads((REPL / "posts.json").read_text())
    return meta, z, posts


def sha() -> str:
    return subprocess.run(
        ["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True, cwd=OUTDIR
    ).stdout.strip()


def pictures(a: dict) -> float:
    return float(np.mean([a[m] for m in EYES]))


def save(fig, name: str) -> None:
    frame_panels(fig)
    # the house border insets by a fraction of each side; keep it the same inches top and side
    w, h = fig.get_size_inches()
    edge = fig.artists[-1]
    ey = edge.get_x() * w / h
    edge.set_y(ey)
    edge.set_height(1 - 2 * ey)
    out = OUTDIR / name
    fig.savefig(out, dpi=DPI, facecolor=BG)
    plt.close(fig)
    print(f"wrote {out}  ({out.stat().st_size // 1024}KB)")


def dot_rows(ax, rows, auc_of, null_of=None, ci_of=None, gap_col=True):
    """One row per word: null band, a bar from text to the best picture eye, five eyes."""
    ys = np.arange(len(rows))[::-1]
    for y, r in zip(ys, rows, strict=True):
        a = auc_of(r)
        if null_of is not None:
            nl = null_of(r)
            jit = (np.random.default_rng(y).random(len(nl)) - 0.5) * 0.34
            ax.scatter(nl, y + jit, s=4, color=DIM, alpha=0.55, lw=0, zorder=1)
            hi = np.percentile(nl, 95)
            ax.plot([hi, hi], [y - 0.24, y + 0.24], color=MUTED, lw=1.1, zorder=2)
        best = max(EYES, key=lambda m: a[m])
        lo_, hi_ = sorted([a["text"], a[best]])
        ax.plot([lo_, hi_], [y, y], color=COLOR[best], lw=7, alpha=0.22, solid_capstyle="round")
        if ci_of is not None:
            for m in ("text", best):
                c = ci_of(r, m)
                ax.plot(c, [y, y], color=COLOR[m], lw=1.4, alpha=0.9, zorder=3)
                for e in c:
                    ax.plot([e, e], [y - 0.09, y + 0.09], color=COLOR[m], lw=1.4, zorder=3)
        for m in EYES:
            ax.scatter(a[m], y + DODGE[m], s=74, color=COLOR[m], edgecolor=PANEL, lw=1.6, zorder=5)
        ax.scatter(
            a["text"], y, s=96, marker="D", facecolor=PANEL, edgecolor=TEXT, lw=1.9, zorder=6
        )
        if gap_col:
            g = a[best] - a["text"]
            ax.text(
                1.03,
                y,
                f"{g:+.2f}",
                transform=ax.get_yaxis_transform(),
                color=TEXT if abs(g) >= 0.03 else MUTED,
                fontsize=11.5,
                va="center",
                ha="left",
                fontweight="bold" if abs(g) >= 0.05 else "normal",
            )
            ax.text(
                1.1,
                y,
                f"by {SHORT[best]}",
                transform=ax.get_yaxis_transform(),
                color=MUTED,
                fontsize=9.5,
                va="center",
                ha="left",
            )
    ax.set_ylim(-0.7, len(rows) - 0.3)
    ax.set_yticks(ys)
    ax.set_yticklabels([f"{r['name']}" for r in rows], color=TEXT, fontsize=12)
    ax.tick_params(axis="y", length=0, pad=10)
    for y in ys:
        ax.axhline(y, color="#15151a", lw=0.8, zorder=0)


def strip_legend(fig, handles, y: float, ncol: int = 4) -> None:
    fig.legend(
        handles=handles,
        loc="lower center",
        bbox_to_anchor=(0.5, y),
        fontsize=10,
        frameon=False,
        labelcolor=TEXT,
        ncol=ncol,
        columnspacing=2.2,
        handletextpad=0.6,
    )


def legend_handles(null=True):
    h = [
        Line2D([], [], marker="D", ls="", mfc=PANEL, mec=TEXT, mew=1.9, ms=8.5, label=LABEL["text"])
    ]
    h += [
        Line2D([], [], marker="o", ls="", mfc=COLOR[m], mec=PANEL, ms=9, label=LABEL[m])
        for m in EYES
    ]
    if null:
        h += [
            Line2D([], [], marker="o", ls="", mfc=DIM, mec=DIM, ms=4, label="shuffled answers"),
            Line2D([], [], color=MUTED, lw=1.1, label="95th percentile of shuffles"),
        ]
    return h


def fig01(meta, z):
    rows = sorted(meta["words"], key=lambda r: max(r["auc"][m] for m in EYES) - r["auc"]["text"])
    n_yes = sum(r["yes"] for r in rows)
    n_not = sum(r["not"] for r in rows)
    gaps = {r["name"]: max(r["auc"][m] for m in EYES) - r["auc"]["text"] for r in rows}
    big = [n for n, g in sorted(gaps.items(), key=lambda t: -t[1]) if g >= 0.1]
    up = sum(np.percentile(contrast(meta, z, r, EYES, ["text"]), 2.5) > 0 for r in rows)
    down = sum(np.percentile(contrast(meta, z, r, EYES, ["text"]), 97.5) < 0 for r in rows)
    lead_txt = (
        "Text is never the best eye. "
        if min(gaps.values()) > 0
        else "Text is the best eye on few words. "
    )
    fig, top = figure(
        16,
        11.2,
        1,
        "Section 76 · which eye sees each word",
        lead_txt + f"On {', '.join(big[:-1])} and {big[-1]}, a picture eye ranks the answers "
        f"{min(gaps[n] for n in big):.2f} to {max(gaps[n] for n in big):.2f} AUC better",
        f"{n_yes:,} yes and {n_not:,} not across {len(rows)} words · held out by creator "
        f"({meta['folds']} folds x {meta['repeats']} splits), each held-out post placed among all "
        f"{meta['posts_in_archive']:,} posts · every space {meta['dims_per_space']} standardized "
        f"axes, one logistic fit (C={meta['C']}) · null: {meta['shuffles']} answer shuffles · "
        f"whiskers: 95% of {meta['bootstraps']:,} creator resamples · {sha()}",
    )
    ax = fig.add_axes((0.15, 0.135, 0.68, top - 0.145))
    style_axes(ax)
    j = {m: i for i, m in enumerate(meta["models"])}

    def ci(r, m):
        b = z[f"{r['slug']}__boot"][:, j[m]]
        return np.percentile(b, [2.5, 97.5])

    dot_rows(
        ax,
        rows,
        lambda r: r["auc"],
        null_of=lambda r: z[f"{r['slug']}__null"][:, : len(meta["models"]) - 1].ravel(),
        ci_of=ci,
    )
    ax.set_xlim(0.38, 1.0)
    ax.axvline(0.5, color=RED, lw=0.9, ls=(0, (4, 4)), alpha=0.7, zorder=0)
    ax.set_xlabel(
        "AUC on creators never seen: how often a yes post is placed above a not post",
        fontsize=11,
    )
    ax.text(
        0.5,
        len(rows) - 0.45,
        "chance",
        color=RED,
        fontsize=9.5,
        ha="center",
        va="bottom",
        alpha=0.9,
    )
    ax.text(
        1.03,
        len(rows) - 0.42,
        "best picture\nminus text",
        transform=ax.get_yaxis_transform(),
        color=MUTED,
        fontsize=9.5,
        va="bottom",
    )
    panel_title(ax, "Rows ordered by how far the best picture eye leads text", 90)
    strip_legend(fig, legend_handles(), 0.022)
    verdict(
        fig,
        f"the four picture eyes, averaged, beat text on {up} of {len(rows)} words; "
        f"text beats them on {down}",
    )
    save(fig, "01-five-eyes.png")


def contrast(meta, z, r, a: list[str], b: list[str]):
    j = {m: i for i, m in enumerate(meta["models"])}
    bt = z[f"{r['slug']}__boot"]
    return bt[:, [j[m] for m in a]].mean(1) - bt[:, [j[m] for m in b]].mean(1)


def ridge(ax, rows, dist_of, obs_of, color, xlim):
    ys = np.arange(len(rows))[::-1]
    grid = np.linspace(*xlim, 400)
    for y, r in zip(ys, rows, strict=True):
        d = dist_of(r)
        bw = 1.06 * d.std() * len(d) ** (-1 / 5)
        dens = np.exp(-0.5 * ((grid[:, None] - d[None, :]) / bw) ** 2).sum(1)
        dens = dens / dens.max() * 0.78
        lo, hi = np.percentile(d, [2.5, 97.5])
        inside = (grid >= lo) & (grid <= hi)
        ax.fill_between(grid, y, y + dens, color=color, alpha=0.16, lw=0)
        ax.fill_between(grid, y, y + dens, where=inside, color=color, alpha=0.42, lw=0)
        ax.plot(grid, y + dens, color=color, lw=1.2)
        o = obs_of(r)
        ax.plot([o, o], [y, y + 0.82], color=TEXT, lw=1.6)
        p = float((d <= 0).mean()) if o > 0 else float((d >= 0).mean())
        ax.text(
            1.025,
            y + 0.3,
            f"{o:+.3f}" + ("" if p < 0.025 else "\ncrosses 0"),
            transform=ax.get_yaxis_transform(),
            color=TEXT if p < 0.025 else MUTED,
            fontsize=10.5,
            fontweight="bold" if p < 0.025 else "normal",
            ha="left",
            va="center",
            linespacing=1.1,
        )
    ax.axvline(0, color=RED, lw=1.2, zorder=0)
    ax.set_xlim(*xlim)
    ax.set_ylim(-0.25, len(rows) - 0.05)
    ax.set_yticks(ys + 0.25)
    ax.set_yticklabels([r["name"] for r in rows], color=TEXT, fontsize=12)
    ax.tick_params(axis="y", length=0, pad=10)
    for y in ys:
        ax.axhline(y, color="#1d1d24", lw=0.8, zorder=0)


def fig02(meta, z):
    rows = sorted(meta["words"], key=lambda r: pictures(r["auc"]) - r["auc"]["text"])
    fig, top = figure(
        16,
        10.6,
        2,
        "Section 76 · two contrasts fixed before looking",
        "The lead comes from what the pictures show. Style beats meaning on one word, "
        + ", ".join(
            r["name"]
            for r in rows
            if np.percentile(contrast(meta, z, r, ["csd"], ["siglip2"]), 2.5) > 0
        )
        + ", the only word about format rather than subject",
        f"Each ridge: {meta['bootstraps']:,} creator resamples of one AUC difference, the same "
        "resample for both sides, so the difference is paired · darker band: its middle 95% · "
        "white tick: the observed difference · the four picture eyes are averaged, so no eye is "
        f"picked after the fact · {sha()}",
    )
    h = top - 0.145
    left = fig.add_axes((0.13, 0.135, 0.33, h))
    right = fig.add_axes((0.575, 0.135, 0.33, h))
    for ax in (left, right):
        style_axes(ax)
    ridge(
        left,
        rows,
        lambda r: contrast(meta, z, r, EYES, ["text"]),
        lambda r: pictures(r["auc"]) - r["auc"]["text"],
        PURPLE,
        (-0.12, 0.26),
    )
    ridge(
        right,
        rows,
        lambda r: contrast(meta, z, r, ["csd"], ["siglip2"]),
        lambda r: r["auc"]["csd"] - r["auc"]["siglip2"],
        GOLD,
        (-0.14, 0.12),
    )
    right.set_yticklabels([])
    left.set_xlabel("mean of the four picture eyes minus text (AUC)", fontsize=11)
    right.set_xlabel("CSD (style only) minus SigLIP 2 (what is shown)", fontsize=11)
    panel_title(left, "Pictures against words", 60)
    panel_title(right, "Style against meaning, both from the pixels", 60)
    hl = [
        Line2D([], [], color=PURPLE, lw=6, alpha=0.5, label="pictures minus text, middle 95%"),
        Line2D([], [], color=GOLD, lw=6, alpha=0.5, label="style minus meaning, middle 95%"),
        Line2D([], [], color=TEXT, lw=1.6, label="observed difference"),
        Line2D([], [], color=RED, lw=1.2, label="no difference"),
    ]
    strip_legend(fig, hl, 0.022)
    up = sum(np.percentile(contrast(meta, z, r, EYES, ["text"]), 2.5) > 0 for r in rows)
    style_up = sum(np.percentile(contrast(meta, z, r, ["csd"], ["siglip2"]), 2.5) > 0 for r in rows)
    verdict(
        fig,
        f"pictures beat words on {up} of {len(rows)}, words beat pictures on none; "
        f"style beats meaning on {style_up}",
    )
    save(fig, "02-two-contrasts.png")


def tile(key: str, posts: dict, h: int = 520) -> np.ndarray:
    name = posts[key]["cover"]
    p = CONTENT / key / ("frames" if name.startswith("f-") else "") / name
    im = Image.open(p).convert("RGB")
    w = int(h * 9 / 16)
    s = max(w / im.width, h / im.height)
    im = im.resize((max(w, round(im.width * s)), max(h, round(im.height * s))), Image.LANCZOS)
    x0, y0 = (im.width - w) // 2, (im.height - h) // 2
    return np.asarray(im.crop((x0, y0, x0 + w, y0 + h)))


def fig03(meta, z, posts):
    lead = max(meta["words"], key=lambda r: pictures(r["auc"]) - r["auc"]["text"])
    held = min(meta["words"], key=lambda r: pictures(r["auc"]) - r["auc"]["text"])
    per = 8
    bands = []
    for r in (lead, held):
        s = r["slug"]
        keys, y = z[f"{s}__keys"], z[f"{s}__y"]
        pic = np.mean([z[f"{s}__pct__{m}"] for m in EYES], axis=0)
        txt = z[f"{s}__pct__text"]
        yes = np.flatnonzero(y == 1)
        a = yes[np.argsort(-(pic[yes] - txt[yes]))][:per]
        b = yes[np.argsort(-(txt[yes] - pic[yes]))][:per]
        bands.append((r, "the pictures found, the words missed", a, pic, txt, keys))
        bands.append((r, "the words found, the pictures missed", b, pic, txt, keys))
    W, H = 16.0, 19.9
    tw = (W - 2 * 0.56 - 7 * 0.16) / per  # tile width in inches, 8 to a row
    th = tw * 16 / 9
    fig, top = figure(
        W,
        H,
        3,
        "Section 76 · the check against the frames",
        f"Yes posts the two kinds of eye disagree on most, for {lead['name']} "
        f"(pictures lead most) and {held['name']} (pictures lead least)",
        "Each tile is the post's middle frame · bars under it: where the held-out fits placed it "
        f"among all {meta['posts_in_archive']:,} posts, the four picture eyes averaged "
        "(purple) and text (ivory); full bar = the very top of the archive · every post here is "
        "one the owner said yes to",
    )
    y_in = (1 - top) * H - 0.45  # inches from the top; no panel titles to leave room for
    for i, (r, cap, idx, pic, txt, keys) in enumerate(bands):
        fig.text(
            0.56 / W,
            1 - (y_in + 0.3) / H,
            f"{r['name']}: {cap}",
            color=TEXT,
            fontsize=13.5,
            va="baseline",
        )
        ty = y_in + 0.48
        for k, at in enumerate(idx):
            x = 0.56 + k * (tw + 0.16)
            ax = fig.add_axes((x / W, 1 - (ty + th) / H, tw / W, th / H))
            ax.imshow(tile(str(keys[at]), posts), aspect="auto")
            ax.set_xticks([])
            ax.set_yticks([])
            for sp in ax.spines.values():
                sp.set_color(FRAME)
            ax._is_colorbar = True
            for n, (v, c) in enumerate(((pic[at], PURPLE), (txt[at], TEXT))):
                bx = fig.add_axes(
                    (x / W, 1 - (ty + th + 0.1 + n * 0.13 + 0.08) / H, tw / W, 0.08 / H)
                )
                bx.barh([0], [1], color="#1a1a20", height=1)
                bx.barh([0], [v], color=c, height=1)
                bx.set_xlim(0, 1)
                bx.axis("off")
                bx._is_colorbar = True
            fig.text(
                x / W,
                1 - (ty + th + 0.52) / H,
                f"pictures {pic[at]:.2f} · text {txt[at]:.2f}",
                color=MUTED,
                fontsize=9,
                va="top",
            )
        y_in = ty + th + 0.82
    fig.legend(
        handles=[
            Line2D([], [], color=PURPLE, lw=6, label="placed by the picture eyes (averaged)"),
            Line2D([], [], color=TEXT, lw=6, label="placed by text"),
        ],
        loc="lower center",
        bbox_to_anchor=(0.5, 0.012),
        frameon=False,
        fontsize=10,
        facecolor=BG,
        edgecolor=FRAME,
        labelcolor=TEXT,
        ncol=2,
    )
    verdict(fig, "read the tiles: each row should look like its word")
    save(fig, "03-disagreements.png")


def fig04(meta, z):
    rows = [r for r in meta["words"] if r["random_auc"]]
    rows = sorted(
        rows, key=lambda r: max(r["random_auc"][m] for m in EYES) - r["random_auc"]["text"]
    )
    fig, top = figure(
        16,
        6.4,
        4,
        "Section 76 · the panel that could undo figure 01",
        "Scored only on posts the page drew at random, the order of the eyes holds",
        "Answers to posts the words page showed because a model chose them (seeds ranked by "
        "SigLIP 2, unsure picks, sure picks) are left out of the score; only the "
        + ", ".join(
            f"{r['name']} {r['random_shown']['yes']} yes / {r['random_shown']['not']} not"
            for r in rows
        )
        + " drawn at random remain · the same held-out fits as figure 01, trained on every "
        "answer · words with fewer than 10 random yes are not scorable here",
    )
    ax = fig.add_axes((0.15, 0.2, 0.68, top - 0.21))
    style_axes(ax)
    dot_rows(ax, rows, lambda r: r["random_auc"])
    ax.set_xlim(0.38, 1.0)
    ax.axvline(0.5, color=RED, lw=0.9, ls=(0, (4, 4)), alpha=0.7, zorder=0)
    ax.set_xlabel("AUC on randomly drawn posts only, creators never seen", fontsize=11)
    panel_title(ax, "Same encoding as figure 01; no null drawn (the scored set is too small)", 90)
    strip_legend(fig, legend_handles(null=False), 0.03, ncol=5)
    held = sum(max(r["random_auc"][m] for m in EYES) > r["random_auc"]["text"] for r in rows)
    verdict(fig, f"a picture eye still leads text on {held} of {len(rows)} scorable words")
    save(fig, "04-random-only.png")


def main() -> None:
    meta, z, posts = load()
    OUTDIR.mkdir(parents=True, exist_ok=True)
    fig01(meta, z)
    fig02(meta, z)
    fig03(meta, z, posts)
    fig04(meta, z)


if __name__ == "__main__":
    main()

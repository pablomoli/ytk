"""A map of every post made of its covers, one per image model, with one word lit.

    uv run python scripts/word_map.py artsy

Each model places similar posts near each other (UMAP), and the covers are snapped to a
grid so none overlap. Posts said to fit the word are shown at full brightness with a
border; the rest are dimmed. Writes ~/.ytk/words-sheets/<word>-map-<view>.png.
"""

from __future__ import annotations

import argparse
import time
from pathlib import Path

import numpy as np
from PIL import Image, ImageEnhance
from scipy.optimize import linear_sum_assignment
from scipy.spatial.distance import cdist

from ytk.ui import words

OUT = Path.home() / ".ytk" / "words-sheets"
COLS, ROWS, TW, TH = 80, 45, 72, 128
VIEWS = {"subject": "siglip2", "structure": "dinov3", "style": "csd"}


def grid(xy: np.ndarray) -> np.ndarray:
    """Give every post its own cell, moving each as little as possible."""
    lo, hi = np.percentile(xy, [1, 99], axis=0)
    p = np.clip((xy - lo) / (hi - lo), 0, 1) * [COLS - 1, ROWS - 1]
    cells = np.stack(np.meshgrid(np.arange(COLS), np.arange(ROWS)), -1).reshape(-1, 2)
    _, at = linear_sum_assignment(cdist(p, cells, "sqeuclidean"))
    return cells[at]


def main() -> None:
    import umap

    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("word")
    a = ap.parse_args()
    v = words.views(wait=True)
    assert v is not None
    lit = set(words.load_word(a.word)["yes"])
    t0 = time.time()
    thumbs: list[Image.Image | None] = []
    for i, k in enumerate(v.keys):
        f = words.CONTENT / k / "frames" / "f-0.jpg"
        thumbs.append(Image.open(f).convert("RGB").resize((TW, TH)) if f.exists() else None)
        if (i + 1) % 500 == 0:
            rate = (i + 1) / (time.time() - t0)
            print(
                f"covers {i + 1}/{len(v.keys)}  {rate:.0f}/s  {(len(v.keys) - i - 1) / rate:.0f} s left",
                flush=True,
            )
    OUT.mkdir(parents=True, exist_ok=True)
    for name, space in VIEWS.items():
        xy = umap.UMAP(n_neighbors=20, min_dist=0.3, metric="cosine", random_state=0).fit_transform(
            v.spaces[space]
        )
        cell = grid(np.asarray(xy, np.float64))
        sheet = Image.new("RGB", (COLS * TW, ROWS * TH), (8, 8, 10))
        for k, im, (cx, cy) in zip(v.keys, thumbs, cell, strict=True):
            if im is None:
                continue
            if k in lit:
                framed = Image.new("RGB", (TW, TH), (255, 214, 90))
                framed.paste(im.resize((TW - 6, TH - 6)), (3, 3))
                im = framed
            else:
                im = ImageEnhance.Brightness(im).enhance(0.28)
            sheet.paste(im, (int(cx) * TW, int(cy) * TH))
        # How gathered the word is on this map: lit posts among each lit post's 8 grid neighbors.
        at = {(int(x), int(y)): k in lit for k, (x, y) in zip(v.keys, cell, strict=True)}
        near = [
            np.mean(
                [
                    at.get((x + dx, y + dy), False)
                    for dx in (-1, 0, 1)
                    for dy in (-1, 0, 1)
                    if dx or dy
                ]
            )
            for (x, y), on in at.items()
            if on
        ]
        print(
            f"{name}: a lit post's neighbors are lit {np.mean(near):.0%} of the time (chance {len(lit) / len(v.keys):.0%})"
        )
        sheet.save(OUT / f"{a.word}-map-{name}.png")
        print(f"  {OUT / f'{a.word}-map-{name}.png'}", flush=True)


if __name__ == "__main__":
    main()

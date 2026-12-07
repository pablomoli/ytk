"""Bake what the /field page draws: one image of every cover, and a seat per post per image model.

    uv run python scripts/field_bake.py          # everything; needs umap, so the dev environment
    uv run python scripts/field_bake.py tiles    # only the close-up tiles

Writes ~/.ytk/content/field/: atlas.jpg and field.json, then tiles/<post>.jpg, which carry
each cover's depth where scripts/field_depth.py has left one.
"""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import numpy as np
from PIL import Image
from scipy.optimize import linear_sum_assignment

from ytk.ui import words

CELL = (40, 72)  # one cover's cell in the atlas, width by height
COLS = 80
TILE = (204, 362)  # a cover up close; its depth sits beside it in the same picture
ARRANGE = {"subject": "siglip2", "structure": "dinov3", "style": "csd"}


def lattice(n: int) -> np.ndarray:
    """n evenly spread points on the unit sphere (golden-angle spiral)."""
    i = np.arange(n) + 0.5
    y = 1 - 2 * i / n
    r = np.sqrt(1 - y * y)
    t = np.pi * (3 - np.sqrt(5)) * i
    return np.c_[r * np.cos(t), y, r * np.sin(t)]


def on_sphere(x: np.ndarray, seed: int = 0) -> np.ndarray:
    import umap

    e = umap.UMAP(
        n_neighbors=20, min_dist=0.3, metric="cosine", output_metric="haversine", random_state=seed
    ).fit_transform(x)
    return np.c_[
        np.sin(e[:, 0]) * np.cos(e[:, 1]), np.cos(e[:, 0]), np.sin(e[:, 0]) * np.sin(e[:, 1])
    ]


def align(p: np.ndarray, ref: np.ndarray) -> np.ndarray:
    """Turn p as a whole so it lies closest to ref; a mirror image is allowed."""
    u, _, vt = np.linalg.svd(p.T @ ref)
    return p @ (u @ vt)


def seat(p: np.ndarray, spots: np.ndarray) -> np.ndarray:
    """Give every post its own lattice spot, keeping each as near its place as possible."""
    _, col = linear_sum_assignment(-(p @ spots.T))
    return spots[col]


def cover(post: Path) -> Path | None:
    for f in (post / "frames" / "f-0.jpg", post / "slide-1.webp", post / "slide-1.jpg"):
        if f.is_file():
            return f
    return None


def tiles(root: Path, keys: list[str]) -> None:
    """One picture per post for the close-up tier: its cover on the left, its depth on the right."""
    out = root / "field"
    (out / "tiles").mkdir(exist_ok=True)
    n = len(keys)
    t, deep = time.perf_counter(), 0
    for i, k in enumerate(keys):
        f = cover(root / k)
        if f is not None:
            # a post with no depth stays flat: mid gray is no relief
            tile = Image.new("RGB", (TILE[0] * 2, TILE[1]), (128, 128, 128))
            with Image.open(f) as im:
                tile.paste(im.convert("RGB").resize(TILE, Image.Resampling.LANCZOS), (0, 0))
            d = out / "depth" / f"{k}.png"
            if d.is_file():
                with Image.open(d) as im:
                    g = im.convert("L")
                tile.paste(g.resize(TILE, Image.Resampling.BICUBIC), (TILE[0], 0))
                deep += 1
            tile.save(out / "tiles" / f"{k}.jpg", quality=88)
        if i % 500 == 499 or i == n - 1:
            rate = (i + 1) / (time.perf_counter() - t)
            print(f"tiles {i + 1}/{n}, {rate:.0f}/s, {(n - i - 1) / rate:.0f} s left", flush=True)
    print(f"wrote {n} tiles; {deep} posts have depth")


def main() -> None:
    root = words.CONTENT
    out = root / "field"
    out.mkdir(exist_ok=True)
    if sys.argv[1:] == ["tiles"]:
        tiles(root, json.loads((out / "field.json").read_text())["keys"])
        return
    v = words.views(root, wait=True)
    assert v is not None
    keys, n = v.keys, len(v.keys)
    spots = lattice(n)

    layouts: dict[str, list[list[float]]] = {}
    ref = None
    for name, space in ARRANGE.items():
        t = time.perf_counter()
        p = on_sphere(v.spaces[space])
        p = p if ref is None else align(p, ref)
        ref = p if ref is None else ref
        layouts[name] = np.round(seat(p, spots), 4).tolist()
        print(f"{name}: seated {n} posts in {time.perf_counter() - t:.0f} s", flush=True)

    rows = -(-n // COLS)
    atlas = Image.new("RGB", (COLS * CELL[0], rows * CELL[1]), (14, 14, 16))
    aspect, day = [], []
    t = time.perf_counter()
    for i, k in enumerate(keys):
        f = cover(root / k)
        ar = 0.5625
        if f is not None:
            with Image.open(f) as im:
                ar = im.width / im.height
                tile = im.convert("RGB").resize(CELL, Image.Resampling.LANCZOS)
            atlas.paste(tile, ((i % COLS) * CELL[0], (i // COLS) * CELL[1]))
        aspect.append(round(ar, 3))
        read = root / k / "read.json"
        stamp = json.loads(read.read_text()).get("timestamp") if read.is_file() else None
        day.append(int(stamp) // 86400 if stamp else None)
        if i % 500 == 499 or i == n - 1:
            rate = (i + 1) / (time.perf_counter() - t)
            print(f"covers {i + 1}/{n}, {rate:.0f}/s, {(n - i - 1) / rate:.0f} s left", flush=True)
    atlas.save(out / "atlas.jpg", quality=90)
    (out / "field.json").write_text(
        json.dumps(
            {
                "keys": keys,
                "aspect": aspect,
                "day": day,
                "cols": COLS,
                "rows": rows,
                "cell": CELL,
                "layouts": layouts,
            }
        )
    )
    print(f"wrote {out}/atlas.jpg ({atlas.width}x{atlas.height}) and field.json")
    tiles(root, keys)


if __name__ == "__main__":
    main()

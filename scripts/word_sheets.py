"""Lay a word's yes posts out once per image model, to see what its looks are.

    uv run python scripts/word_sheets.py artsy

Writes one sheet per view to ~/.ytk/words-sheets/<word>-<view>.png. Each row is a group
of posts that sit together in that view. The row title says how tightly the group holds
together in look (style model) and in subject (meaning model), as a percentile against
random draws of the same size from the word's own posts. A row tight in look and loose
in subject is a look that does not depend on what is shown.
"""

from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from sklearn.cluster import AgglomerativeClustering
from sklearn.linear_model import Ridge

from ytk.ui import words

OUT = Path.home() / ".ytk" / "words-sheets"
TW, TH, COLS, SHOW = 250, 444, 12, 24
FONT = "/System/Library/Fonts/Supplemental/Georgia.ttf"


def unit(x: np.ndarray) -> np.ndarray:
    return x / np.linalg.norm(x, axis=1, keepdims=True)


def cohesion(x: np.ndarray, rows: np.ndarray) -> float:
    s = x[rows] @ x[rows].T
    n = len(rows)
    return float((s.sum() - n) / (n * (n - 1)))


def percentile(x: np.ndarray, rows: np.ndarray, rng: np.random.Generator) -> int:
    """Where this group's cohesion falls among random groups of its size."""
    got = cohesion(x, rows)
    draws = [cohesion(x, rng.choice(len(x), len(rows), replace=False)) for _ in range(400)]
    return round(100 * float(np.mean(np.array(draws) < got)))


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("word")
    ap.add_argument("-k", type=int, default=8)
    a = ap.parse_args()

    v = words.views(wait=True)
    assert v is not None
    index = v.index()
    keys = [k for k in words.load_word(a.word)["yes"] if k in index]
    at = np.array([index[k] for k in keys])
    ph = words._phrases(words.CONTENT)  # pyright: ignore[reportPrivateUsage]
    assert ph is not None
    prompts, text = ph
    sims = v.siglip[at] @ unit(text).T
    rel = sims - sims.mean(1, keepdims=True)
    rel -= rel.mean(0)

    # Style with the subject taken out: what the style model sees that meaning cannot predict.
    fit = Ridge(alpha=10.0).fit(v.spaces["siglip2"], v.spaces["csd"])
    left = v.spaces["csd"] - fit.predict(v.spaces["siglip2"])
    explained = 1 - left.var() / v.spaces["csd"].var()
    print(f"meaning predicts {explained:.0%} of the style model's variance")

    look, subject = unit(v.spaces["csd"][at]), unit(v.spaces["siglip2"][at])
    spaces = {
        "subject": subject,
        "structure": unit(v.spaces["dinov3"][at]),
        "style": look,
        "style-minus-subject": unit(left[at]),
    }
    rng = np.random.default_rng(0)
    font = ImageFont.truetype(FONT, 32)
    OUT.mkdir(parents=True, exist_ok=True)
    for name, x in spaces.items():
        lab = AgglomerativeClustering(n_clusters=a.k, linkage="ward").fit_predict(x)
        rows = []
        for c in range(a.k):
            ii = np.where(lab == c)[0]
            ii = ii[np.argsort(-(x[ii] @ x[ii].mean(0)))]
            pl, ps = percentile(look, ii, rng), percentile(subject, ii, rng)
            top = [prompts[j] for j in np.argsort(-rel[ii].mean(0))[:3]]
            rows.append((pl - ps, pl, ps, ii, top))
        rows.sort(key=lambda r: -r[0])
        lines = sum((min(len(r[3]), SHOW) + COLS - 1) // COLS for r in rows)
        sheet = Image.new(
            "RGB", (COLS * (TW + 6) + 20, len(rows) * 66 + lines * (TH + 6) + 20), (12, 12, 14)
        )
        draw = ImageDraw.Draw(sheet)
        y = 10
        print(f"\n{name}")
        for n, (_, pl, ps, ii, top) in enumerate(rows):
            title = f"{chr(65 + n)}  {len(ii)} posts · look {pl} · subject {ps} · {' / '.join(top)}"
            print("  " + title)
            draw.text((12, y + 12), title, fill=(230, 225, 215), font=font)
            y += 66
            for i, j in enumerate(ii[:SHOW]):
                f = words.CONTENT / keys[j] / "frames" / "f-0.jpg"
                if f.exists():
                    im = Image.open(f).convert("RGB").resize((TW, TH))
                    sheet.paste(im, (10 + (i % COLS) * (TW + 6), y + (i // COLS) * (TH + 6)))
            y += ((min(len(ii), SHOW) + COLS - 1) // COLS) * (TH + 6)
        sheet.save(OUT / f"{a.word}-{name}.png")
        print(f"  {OUT / f'{a.word}-{name}.png'}")


if __name__ == "__main__":
    main()

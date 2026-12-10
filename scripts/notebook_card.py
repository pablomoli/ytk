"""Fit a chart screenshot onto a notebook's gallery card (1200x630, dark ground).

    uv run --group figures python scripts/notebook_card.py docs/assets/<section> <chart.png>

Writes <section>/__marimo__/assets/notebook/opengraph.png, which `marimo run docs/assets/`
shows on the section's card. Title and description live in the notebook's script header.
Shoot charts with scripts/notebook_shots.py.
"""

from __future__ import annotations

import sys
from pathlib import Path

from PIL import Image

W, H = 1200, 630  # OpenGraph card size marimo's gallery expects
BG = (8, 8, 10)  # notebook.css ground


def main(section: Path, src: Path) -> None:
    out = section / "__marimo__/assets/notebook/opengraph.png"
    out.parent.mkdir(parents=True, exist_ok=True)
    im = Image.open(src).convert("RGB")
    s = min(W / im.width, H / im.height)
    im = im.resize((int(im.width * s), int(im.height * s)), Image.LANCZOS)
    card = Image.new("RGB", (W, H), BG)
    card.paste(im, ((W - im.width) // 2, (H - im.height) // 2))
    card.save(out, optimize=True)
    print(out)


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]))

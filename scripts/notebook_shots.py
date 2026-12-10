"""Screenshot every chart of a served marimo notebook, one PNG per chart.

Serve the notebook first (marimo run --headless --port N <notebook>), then:

    uv run --group figures --with playwright python scripts/notebook_shots.py \\
        http://127.0.0.1:N <out_dir>

Writes 00-page.png (the first screen) and NN-chart.png for each Vega chart and
each anywidget, in page order, plus index.txt naming the section each sits under.
Headless Chromium only.
"""

from __future__ import annotations

import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

SELECTOR = ".vega-embed, .marimo-anywidget, [data-anywidget]"
STABLE_S = 15  # chart count unchanged this long = every cell has rendered
MAX_S = 600  # section 17 takes about 150 s on first render


def main(url: str, out: Path) -> None:
    out.mkdir(parents=True, exist_ok=True)
    lines = []
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page(viewport={"width": 1600, "height": 1100})
        page.goto(url, wait_until="networkidle", timeout=180_000)
        last, since = -1, 0
        for _ in range(MAX_S):
            n = page.locator(SELECTOR).count()
            since = since + 1 if n == last else 0
            last = n
            if since >= STABLE_S and n > 0:
                break
            page.wait_for_timeout(1000)
        page.screenshot(path=str(out / "00-page.png"))
        charts = page.locator(SELECTOR)
        n = charts.count()
        for i in range(n):
            el = charts.nth(i)
            el.scroll_into_view_if_needed()
            page.wait_for_timeout(700)
            # the nearest heading above the chart names its section
            heading = el.evaluate(
                """el => { let n = el; while (n) { let h = n.previousElementSibling;
                     while (h) { const t = h.querySelector && (h.matches('h1,h2,h3') ? h : h.querySelector('h1,h2,h3'));
                       if (t) return t.textContent.trim(); h = h.previousElementSibling; }
                     n = n.parentElement; } return ''; }"""
            )
            name = f"{i + 1:02d}-chart.png"
            el.screenshot(path=str(out / name))
            lines.append(f"{name}\t{heading}")
        browser.close()
    (out / "index.txt").write_text("\n".join(lines) + "\n")
    print(f"{n} charts -> {out}")


if __name__ == "__main__":
    main(sys.argv[1], Path(sys.argv[2]))

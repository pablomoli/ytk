"""Walk the /field page headless and save a still of each state, with frame rates.

    uv run --with playwright python scripts/field_shot.py <out dir> [url]

Point it at the test hub (scripts/field_test_hub.py): it gives one verdict along the way.
"""

from __future__ import annotations

import sys
import time
from pathlib import Path

from playwright.sync_api import sync_playwright

FPS = """() => new Promise(r => { let n = 0, t = performance.now();
  const f = () => { n++; if (performance.now() - t > 2000) r(Math.round(n / 2)); else requestAnimationFrame(f) };
  requestAnimationFrame(f) })"""


def main() -> None:
    out = Path(sys.argv[1])
    url = sys.argv[2] if len(sys.argv) > 2 else "http://127.0.0.1:6970/field"
    out.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        b = p.chromium.launch(
            headless=True, args=["--use-angle=metal", "--enable-gpu", "--ignore-gpu-blocklist"]
        )
        pg = b.new_page(viewport={"width": 1600, "height": 950}, device_scale_factor=2)
        logs: list[str] = []
        pg.on(
            "console",
            lambda m: (
                logs.append(f"{m.type}: {m.text}") if m.type in ("error", "warning") else None
            ),
        )
        pg.on("pageerror", lambda e: logs.append(f"pageerror: {e}"))
        pg.goto(url)
        pg.wait_for_selector("text=light a word", timeout=30000)
        pg.wait_for_function("!document.body.innerText.includes('gathering')", timeout=60000)
        time.sleep(2.5)
        n = 0

        def shot(name: str, wait: float = 0) -> None:
            nonlocal n
            n += 1
            time.sleep(wait)
            pg.screenshot(path=str(out / f"field_{n:02d}_{name}.png"))
            print(f"shot {n:02d} {name}, {pg.evaluate(FPS)} frames a second", flush=True)

        def word(name: str):
            return pg.get_by_role("button", name=name, exact=True).first

        shot("all")
        pg.keyboard.down("Shift")
        pg.mouse.move(640, 420)
        pg.mouse.down()
        for k in range(16):
            pg.mouse.move(640 + k * 14, 420 + (k % 4) * 30)
        pg.mouse.up()
        pg.keyboard.up("Shift")
        shot("gathered", 6)
        print(pg.inner_text("body")[-420:].replace("\n", " | "), flush=True)
        pg.keyboard.press("Escape")
        pg.keyboard.press("1")
        shot("word", 30)
        pg.get_by_role("button", name="style", exact=False).last.click()
        shot("word_by_style", 3)
        word("all together").click()
        pg.mouse.move(700, 470)
        pg.mouse.wheel(0, -420)
        shot("close", 4)
        pg.mouse.move(760, 470)
        shot("hover", 1.2)
        pg.mouse.click(760, 470)
        shot("reading", 5)
        print(pg.inner_text("body")[-500:].replace("\n", " | "), flush=True)
        pg.mouse.click(430, 300)
        shot("walked_to_kin", 5)
        pg.keyboard.press("y")
        shot("after_yes", 5)
        pg.keyboard.press("k")
        shot("without_kin", 3)
        pg.keyboard.press("Escape")
        pg.mouse.wheel(0, 420)
        time.sleep(2)
        pg.keyboard.press("p")
        shot("models_part", 4)
        pg.keyboard.press("1")
        word("style").click()
        shot("moving", 1.2)
        shot("style", 3)
        word("date").click()
        shot("date", 4)
        word("against").click()
        shot("against", 7)
        print("\n".join(logs[:20]))
        b.close()


if __name__ == "__main__":
    main()

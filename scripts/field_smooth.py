"""How smooth /field is: frame times over a fixed tour, and how long a word takes to arrive.

    uv run --with playwright python scripts/field_smooth.py [url]

Read-only (no verdicts), so it may point at the live hub. Every leg prints the median and
worst frame, and how many frames ran long enough to be seen as a hitch.
"""

from __future__ import annotations

import sys
import time

from playwright.sync_api import Page, sync_playwright

LONG = 34  # ms: a frame this late skipped at least one refresh at 60 a second
WATCH = """() => { window.__dts = []; let last = performance.now();
  const f = (now) => { window.__dts.push(now - last); last = now; requestAnimationFrame(f) };
  requestAnimationFrame(f) }"""


def leg(pg: Page, name: str, act, hold: float) -> None:
    pg.evaluate("window.__dts.length = 0")
    act()
    time.sleep(hold)
    d = sorted(pg.evaluate("window.__dts.slice(1)"))
    if not d:
        print(f"{name:<28} no frames", flush=True)
        return
    at = lambda q: d[min(len(d) - 1, int(q * len(d)))]
    late = sum(1 for x in d if x > LONG)
    print(
        f"{name:<28} median {at(0.5):5.1f} ms   95th {at(0.95):5.1f}   worst {d[-1]:6.1f}"
        f"   hitches {late:3d} of {len(d)}",
        flush=True,
    )


def main() -> None:
    url = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:6970/field"
    with sync_playwright() as p:
        b = p.chromium.launch(
            headless=True, args=["--use-angle=metal", "--enable-gpu", "--ignore-gpu-blocklist"]
        )
        pg = b.new_page(viewport={"width": 1600, "height": 950}, device_scale_factor=2)
        t = time.perf_counter()
        pg.goto(url)
        pg.wait_for_selector("text=light a word", timeout=60000)
        pg.wait_for_function("!document.body.innerText.includes('gathering')", timeout=60000)
        print(f"{'page ready':<28} {time.perf_counter() - t:.1f} s", flush=True)
        pg.evaluate(WATCH)
        time.sleep(2)

        def drag() -> None:
            pg.mouse.move(700, 480)
            pg.mouse.down()
            for k in range(60):
                pg.mouse.move(700 + k * 6, 480 + k)
                time.sleep(0.016)
            pg.mouse.up()

        def zoom() -> None:
            pg.mouse.move(800, 475)
            for _ in range(24):
                pg.mouse.wheel(0, -160)
                time.sleep(0.03)

        def word(key: str):
            def go() -> None:
                t0 = time.perf_counter()
                try:
                    # armed before the key goes down, so a fast answer is not missed
                    with pg.expect_response(lambda r: "/scores" in r.url, timeout=6000):
                        pg.keyboard.press(key)
                    took = f"{(time.perf_counter() - t0) * 1000:.0f} ms"
                except Exception:
                    took = "already in hand"
                print(f"{'  word ' + key + ' arrived':<28} {took}", flush=True)

            return go

        leg(pg, "at rest, every cover", lambda: None, 3)
        leg(pg, "turning", drag, 2)
        leg(pg, "zooming in, covers sharpen", zoom, 4)
        leg(pg, "turning up close", drag, 2)
        leg(pg, "first word", word("1"), 3)
        leg(pg, "second word", word("2"), 3)
        leg(pg, "back to the first", word("1"), 3)
        leg(pg, "reading a post", lambda: pg.mouse.click(800, 475), 4)
        leg(pg, "stepping to its neighbor", lambda: pg.mouse.click(560, 475), 4)
        leg(pg, "back out", lambda: pg.keyboard.press("Escape"), 3)
        b.close()


if __name__ == "__main__":
    main()

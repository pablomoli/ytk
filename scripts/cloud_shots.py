"""Stills of /cloud from a headless browser, to look at before a change to it is called done.

    uv run --with playwright python scripts/cloud_shots.py <out dir> [--url http://localhost:5174/cloud] [--camera clip.y4m]

Each still is one state: the cloud, a word gathered into a cover, another cover, its name, one
post picked. With --camera the browser is given that clip as its webcam and the hands are turned on.
"""

import argparse
import time
from pathlib import Path

from playwright.sync_api import sync_playwright

ap = argparse.ArgumentParser()
ap.add_argument("out", type=Path)
ap.add_argument("--url", default="http://localhost:5174/cloud")
ap.add_argument("--camera", type=Path)
ap.add_argument("--chrome", help="a Chromium binary to use in place of the one Playwright expects")
ap.add_argument("--software", action="store_true", help="draw without the GPU")
a = ap.parse_args()
a.out.mkdir(parents=True, exist_ok=True)

flags = (
    ["--use-angle=swiftshader", "--enable-unsafe-swiftshader"]
    if a.software
    else ["--use-angle=metal"]
)
if a.camera:
    flags += [
        "--use-fake-device-for-media-stream",
        "--use-fake-ui-for-media-stream",
        f"--use-file-for-fake-video-capture={a.camera.resolve()}",
    ]

with sync_playwright() as p:
    browser = p.chromium.launch(headless=True, args=flags, executable_path=a.chrome)
    page = browser.new_page(viewport={"width": 1600, "height": 1000})
    said: list[str] = []
    page.on(
        "console",
        lambda m: said.append(f"{m.type}: {m.text}") if m.type in ("error", "warning") else None,
    )
    page.on("response", lambda r: said.append(f"{r.status} {r.url}") if r.status >= 400 else None)
    page.on("pageerror", lambda e: said.append(f"pageerror: {e}"))

    def shot(name: str, wait: float) -> None:
        time.sleep(wait)
        page.screenshot(path=str(a.out / f"{name}.png"))
        print(name, flush=True)

    page.goto(a.url)
    page.get_by_text("points from").wait_for(timeout=120_000)
    shot("01-cloud", 2.5)
    if a.camera:
        page.keyboard.press("h")
        page.get_by_text("become it").wait_for(timeout=60_000)
        for k in range(6):
            shot(f"h{k + 1}-hands", 1.5)
        page.keyboard.press("m")
        for k in range(4):
            shot(f"m{k + 1}-mirror", 2.0)
    else:
        page.keyboard.press(" ")
        shot("02-leaving", 1.1)
        shot("03-gathered", 3.0)
        page.keyboard.press("ArrowRight")
        shot("04-changing", 0.9)
        shot("05-another-cover", 2.5)
        page.keyboard.press("n")
        shot("06-name", 3.5)
        page.mouse.move(800, 500)
        page.keyboard.down("Shift")
        page.mouse.down()
        page.mouse.move(860, 520, steps=12)
        shot("07-stirred", 0.6)
        page.mouse.up()
        page.keyboard.up("Shift")
        page.keyboard.press("n")
        time.sleep(3.0)
        page.mouse.click(800, 500)
        shot("08-picked", 2.0)
        page.keyboard.press("Escape")
        page.keyboard.press(" ")
        shot("09-let-go", 3.5)
        page.keyboard.press("2")
        page.keyboard.press(" ")
        shot("10-second-word", 4.5)
    fps = page.locator("text=frames a second").all_text_contents()
    print("fps note:", fps or "none (40 or more)")
    print("\n".join(said) or "console clean")
    browser.close()

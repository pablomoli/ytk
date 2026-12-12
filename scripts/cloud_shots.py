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

# feeds the page a made-up hand thirty times a second, in mirror space; cloudHand(null) takes it away
HANDS = """
(() => {
  const make = (o) => {
    const x = (o.x ?? 0) * 1.33, y = o.y ?? 0, size = o.size ?? 0.33;
    const points = new Float32Array(63);
    for (let j = 0; j < 21; j++) points.set([x, y, 0], j * 3);
    // thumb tip and index tip, for the line between them
    if (o.line) { points.set([x, y, 0], 12); points.set([x + o.line[0], y + o.line[1], 0], 24); }
    return {
      points, open: o.open ?? 1, pointing: false, palm: [x, y, 0], size, side: o.side ?? 'right',
      pinch: o.pinch ?? 1, fingers: o.fingers ?? [true, true, true, true], normal: o.normal ?? [0, 0, 1],
    };
  };
  let now = [];
  window.cloudHand = (a, b) => { now = a === null ? [] : [make(a), ...(b ? [make(b)] : [])]; };
  setInterval(() => {
    const frame = { t: performance.now() / 1000, aspect: 1.33, hands: now, face: null };
    window.cloud.setHands({ present: now.length > 0, gather: null, wind: [], hold: null }, frame);
  }, 33);
})()
"""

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
        page.keyboard.press("b")
        for k in range(3):
            shot(f"b{k + 1}-become", 2.0)
        page.keyboard.press("s")
        for k in range(3):
            shot(f"s{k + 1}-slice", 2.0)
        page.keyboard.press("c")
        for k in range(5):
            shot(f"c{k + 1}-creature", 2.2)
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
        page.keyboard.press(" ")
        time.sleep(2.5)
        # reach in with the pointer: the post under it stands out, a click opens it
        page.keyboard.press("r")
        page.mouse.move(820, 470)
        page.mouse.move(830, 480, steps=4)
        shot("11-reach-hover", 1.2)
        page.mouse.click(830, 480)
        shot("12-opened", 3.0)
        page.keyboard.press("Escape")
        page.mouse.move(40, 300)
        time.sleep(1.0)
        # scripted hands: a pinch pulls a post out with its strand, a second hand lays it out
        page.evaluate(HANDS)
        page.evaluate("cloudHand({})")
        time.sleep(0.8)
        page.evaluate("cloudHand({pinch: 0.1, fingers: [false, true, true, true]})")
        time.sleep(0.4)
        page.evaluate(
            "cloudHand({pinch: 0.1, fingers: [false, true, true, true], x: 0.55, y: 0.15})"
        )
        shot("13-strand", 1.6)
        page.evaluate(
            "cloudHand({pinch: 0.1, fingers: [false, true, true, true], x: 0.3, size: 0.5})"
        )
        time.sleep(0.8)
        page.evaluate("cloudHand({x: 0.3, size: 0.5})")
        shot("15-pulled-open", 3.0)
        page.keyboard.press("Escape")
        time.sleep(1.0)
        # a fist scoops a handful; it is let go in the middle, so nothing is said about any post
        page.evaluate("cloudHand({})")
        time.sleep(0.6)
        page.evaluate("cloudHand({open: 0.05, fingers: [false, false, false, false], pinch: 0.2})")
        shot("16-scooped", 1.6)
        # the left hand, closed, takes hold of the sphere: moved it turns it, nearer zooms in
        page.evaluate("cloudHand({})")
        time.sleep(0.5)
        page.evaluate(
            "cloudHand({side: 'left', open: 0.05, fingers: [false, false, false, false], x: -0.6})"
        )
        time.sleep(0.4)
        page.evaluate(
            "cloudHand({side: 'left', open: 0.05, fingers: [false, false, false, false], x: -0.1, size: 0.42})"
        )
        shot("17-left-turns", 1.5)
        page.evaluate("cloudHand({})")
        time.sleep(0.8)
        # the creature: the right hand's finger gap shapes it, the left hand's thumb-index line rolls it
        page.keyboard.press("c")
        page.evaluate("cloudHand({x: 0.7, pinch: 1.2})")
        shot("20-creature-apart", 5.0)
        page.evaluate("cloudHand({x: 0.7, pinch: 0.15})")
        shot("21-creature-together", 2.0)
        page.evaluate(
            "cloudHand({x: 0.7, pinch: 0.6}, {side: 'left', x: -0.7, pinch: 1.0, line: [0.2, 0.1]})"
        )
        shot("22-creature-rolled", 1.5)
        page.evaluate("cloudHand(null)")
        page.keyboard.press("c")
        time.sleep(2.5)
        # a pane: by a turned hand, then by the pointer
        page.keyboard.press("s")
        page.evaluate("cloudHand({})")
        shot("18-slice-flat", 1.5)
        page.evaluate("cloudHand({normal: [0.8, 0.2, 0.56], x: 0.2})")
        shot("18-slice-turned", 1.5)
        page.evaluate("cloudHand(null)")
        page.mouse.move(700, 500)
        page.mouse.move(720, 500, steps=3)
        shot("19-slice-pointer", 1.5)
    fps = page.locator("text=frames a second").all_text_contents()
    print("fps note:", fps or "none (40 or more)")
    print("\n".join(said) or "console clean")
    browser.close()

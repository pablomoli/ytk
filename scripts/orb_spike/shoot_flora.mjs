// Headless stills of the orb's flora looks on the globe, themes lens: one frame per look, plus one close in,
// then the flower: opening, in its covers, in each look, and from above.
// node scripts/orb_spike/shoot_flora.mjs <outdir>. Never opens the inbox: the newest pending items are private notes.
import { chromium } from "../../web/node_modules/playwright/index.mjs";
import { mkdirSync } from "node:fs";
const out = process.argv[2];
mkdirSync(out, { recursive: true });
const browser = await chromium.launch({ headless: true, args: ["--use-gl=angle", "--use-angle=metal", "--enable-unsafe-swiftshader"] });
const page = await (await browser.newContext({ viewport: { width: 1440, height: 900 }, deviceScaleFactor: 2 })).newPage();
const errors = [];
page.on("console", (m) => { if (m.type() === "error" && !m.text().includes("ERR_FAILED")) errors.push(m.text()); });
page.on("pageerror", (e) => errors.push(String(e)));
await page.route("**/*", (r) => (r.request().method() === "GET" ? r.continue() : r.abort()));
await page.goto("http://localhost:8877/orb", { waitUntil: "networkidle" });
await page.waitForSelector("canvas");
await page.waitForTimeout(6000);
await page.locator('[data-orb-lens="lattice"]').click();
await page.locator('[data-orb-view="globe"]').click();
await page.waitForTimeout(4500);
await page.locator("[data-orb-flora]").click();
const looks = await page.locator("[data-orb-flora-look]").evaluateAll((els) => els.map((e) => e.dataset.orbFloraLook));
for (const [k, look] of looks.entries()) {
  await page.locator(`[data-orb-flora-look="${look}"]`).click();
  await page.mouse.move(720, 890);
  await page.waitForTimeout(1500);
  await page.screenshot({ path: `${out}/${k + 1}-${look}.png` });
  // the sphere alone, close enough to judge a single tile's shape
  await page.screenshot({ path: `${out}/${k + 1}-${look}-close.png`, clip: { x: 760, y: 300, width: 420, height: 300 } });
}
// the flower: in its covers, then in each look, then from above
await page.locator("[data-orb-flora]").click();
await page.locator("[data-orb-flower]").click();
await page.mouse.move(720, 890);
await page.waitForTimeout(1300);
await page.screenshot({ path: `${out}/flower-0-opening.png` });
await page.waitForTimeout(3200);
await page.screenshot({ path: `${out}/flower-1-covers.png` });
await page.locator("[data-orb-flora]").click();
for (const look of looks) {
  await page.locator(`[data-orb-flora-look="${look}"]`).click();
  await page.mouse.move(720, 890);
  await page.waitForTimeout(1500);
  await page.screenshot({ path: `${out}/flower-2-${look}.png` });
}
await page.mouse.move(1000, 400);
await page.mouse.down();
await page.mouse.move(1040, 620, { steps: 12 });
await page.mouse.up();
await page.mouse.move(720, 890);
await page.waitForTimeout(1500);
await page.screenshot({ path: `${out}/flower-3-above.png` });
console.log("looks:", looks, "errors:", errors.length ? errors : "none");
await browser.close();

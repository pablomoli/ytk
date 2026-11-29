import { expect, test } from "vitest";
import { flowerSeats } from "./flower";

const themes = Array.from({ length: 400 }, (_, i) => (i % 40 === 0 ? -1 : i % 7 === 0 ? 0 : (i % 5) + 1));
const order = themes.map((_, i) => i);

test("every tile gets a finite seat, a unit face and a unit up, inside the reach", () => {
  const f = flowerSeats(themes, order, 0.09, 1.45);
  for (let i = 0; i < themes.length; i++) {
    const [x, y, z] = f.pos.subarray(i * 3, i * 3 + 3);
    expect(Number.isFinite(x + y + z)).toBe(true);
    expect(Math.hypot(x, z)).toBeLessThanOrEqual(1.45 + 1e-4);
    expect(Math.hypot(...f.nrm.subarray(i * 3, i * 3 + 3))).toBeCloseTo(1, 3);
    expect(Math.hypot(...f.up.subarray(i * 3, i * 3 + 3))).toBeCloseTo(1, 3);
    expect(f.size[i * 2 + 1]).toBeGreaterThanOrEqual(0);
    expect(f.size[i * 2 + 1]).toBeLessThanOrEqual(1);
  }
});

test("a petal runs oldest at the base to newest at the tip", () => {
  const f = flowerSeats(themes, order, 0.09);
  const mine = themes.map((th, i) => (th === 1 ? i : -1)).filter((i) => i >= 0);
  const r = (i: number) => Math.hypot(f.pos[i * 3], f.pos[i * 3 + 1] + 0.12, f.pos[i * 3 + 2]);
  expect(r(mine[mine.length - 1])).toBeGreaterThan(r(mine[0]));
});

test("the same notes always make the same flower", () => {
  expect(Array.from(flowerSeats(themes, order, 0.09).pos)).toEqual(Array.from(flowerSeats(themes, order, 0.09).pos));
});

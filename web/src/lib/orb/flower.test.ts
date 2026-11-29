import { expect, test } from "vitest";
import { PLANT_FOOT, plant } from "./flower";

const themes = Array.from({ length: 400 }, (_, i) => (i % 8 === 0 ? -1 : i % 7 === 0 ? 0 : (i % 5) + 1));
const order = themes.map((_, i) => i);

test("every note keeps one seat: finite, with a unit face and a unit growth direction square to it", () => {
  const p = plant(themes, order, 0.09);
  for (let i = 0; i < themes.length; i++) {
    const at = p.pos.subarray(i * 3, i * 3 + 3), f = p.nrm.subarray(i * 3, i * 3 + 3), u = p.up.subarray(i * 3, i * 3 + 3);
    expect(Number.isFinite(at[0] + at[1] + at[2])).toBe(true);
    expect(Math.hypot(f[0], f[1], f[2])).toBeCloseTo(1, 4);
    expect(Math.hypot(u[0], u[1], u[2])).toBeCloseTo(1, 4);
    expect(f[0] * u[0] + f[1] * u[1] + f[2] * u[2]).toBeCloseTo(0, 4);
    expect(p.size[i * 2]).toBeGreaterThan(0);
    expect(p.size[i * 2 + 1]).toBeGreaterThanOrEqual(0);
    expect(p.size[i * 2 + 1]).toBeLessThanOrEqual(1);
  }
});

test("it grows from the ground up: the earliest seats are the lowest", () => {
  const p = plant(themes, order, 0.09);
  const idx = themes.map((_, i) => i).sort((a, b) => p.size[a * 2 + 1] - p.size[b * 2 + 1]);
  const mean = (ids: number[]) => ids.reduce((s, i) => s + p.pos[i * 3 + 1], 0) / ids.length;
  expect(mean(idx.slice(0, 60))).toBeLessThan(mean(idx.slice(-60)));
  expect(Math.min(...idx.map((i) => p.pos[i * 3 + 1]))).toBeLessThan(PLANT_FOOT);
});

test("the same notes always grow the same plant", () => {
  expect(Array.from(plant(themes, order, 0.09).pos)).toEqual(Array.from(plant(themes, order, 0.09).pos));
});

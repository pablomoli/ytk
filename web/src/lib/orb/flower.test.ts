import { expect, test } from "vitest";
import { PLANT_FOOT, PLANT_TOP, plant } from "./flower";

const themes = Array.from({ length: 400 }, (_, i) => (i % 40 === 0 ? -1 : i % 7 === 0 ? 0 : (i % 5) + 1));
const order = themes.map((_, i) => i);
const aspects = themes.map((_, i) => (i % 3 === 0 ? 0.56 : 1.78));

test("every tile gets a finite seat with a unit face and a unit up square to it", () => {
  const p = plant(themes, order, aspects, 0.09);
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

test("a blossom to a theme, each on a stem that starts at the foot and ends in its heart", () => {
  const p = plant(themes, order, aspects, 0.09);
  expect(p.stems.length).toBe(6);
  for (const s of p.stems) {
    expect(s[1]).toBe(PLANT_FOOT);
    expect(s[s.length - 2]).toBeLessThanOrEqual(PLANT_TOP);
  }
  expect(p.stamens.length % 6).toBe(0);
});

test("the largest theme flowers lowest", () => {
  const p = plant(themes, order, aspects, 0.09);
  const tops = p.stems.map((s) => s[s.length - 2]);
  expect(tops[0]).toBe(Math.min(...tops));
});

test("the same notes always grow the same plant", () => {
  expect(Array.from(plant(themes, order, aspects, 0.09).pos)).toEqual(Array.from(plant(themes, order, aspects, 0.09).pos));
});

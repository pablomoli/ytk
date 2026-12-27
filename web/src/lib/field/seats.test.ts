import { expect, test } from "vitest";
import { coilSeats, forms, formsByRank, kinGroups, nextUnsure, planeSeats, PLANE_HALF, ranks, sphereSeats } from "./seats";

test("ranks place values 0..1, nulls last", () => {
  expect(Array.from(ranks([30, null, 10, 20]), (v) => Math.round(v * 3))).toEqual([2, 3, 0, 1]);
});

test("the plane puts a post across by one word and up by the other", () => {
  const s = planeSeats([0.1, 0.9, 0.5], [0.9, 0.1, 0.5]);
  expect(s.pos[0]).toBeCloseTo(-PLANE_HALF);
  expect(s.pos[1]).toBeCloseTo(PLANE_HALF);
  expect(s.pos[3]).toBeCloseTo(PLANE_HALF);
  expect(Array.from(s.nrm.slice(0, 3))).toEqual([0, 0, 1]);
});

test("the coil climbs with the date and faces outward", () => {
  const s = coilSeats([5, 1, 9, null, 3, 7]);
  expect(s.pos[1 * 3 + 1]).toBeLessThan(s.pos[2 * 3 + 1]);
  expect(Math.hypot(s.nrm[0], s.nrm[2])).toBeCloseTo(1);
});

test("a taught yes is whole and leans out, a firm no is dust, the rest follow the model", () => {
  const word = { yes: ["a"], seen: ["d"], no: ["b"], p: { a: 0.2, b: 0.9, c: 0.9, d: 0.1 } };
  const f = forms(["a", "b", "c", "d"], word, 0.6);
  expect(Array.from(f.form)).toEqual([1, 0, 1, 0]);
  expect(Array.from(f.lift)).toEqual([1, -1, 0, 0]);
  expect(f.formed).toBe(2);
  expect(forms(["a", "b"], null, 0.6).formed).toBe(2);
});

test("the next post is the least sure of the nearest unjudged", () => {
  const s = sphereSeats([[0, 0, 1], [0.1, 0, 1], [0.2, 0, 1], [5, 0, 1]]);
  const p = [0.5, 0.95, 0.62, 0.6];
  expect(nextUnsure(s, 0, () => false, (i) => p[i], 0.6, 2)).toBe(2);
  expect(nextUnsure(s, 0, (i) => i === 2, (i) => p[i], 0.6, 2)).toBe(3);
});

test("each group of kin takes its nearest that no earlier group took", () => {
  const near = [
    [[1, 2, 3], [], [], []],
    [[2, 1, 0, 3], [], [], []],
  ];
  expect(kinGroups(near, 0, 2)).toEqual([[1, 2], [3]]);
});

test("forming by rank forms the top share", () => {
  const { form, formed } = formsByRank([0.1, 0.9, 0.5, 0.7, 0.3], 0.5);
  expect(formed).toBe(2);
  expect(Array.from(form, (f) => (f > 0.5 ? 1 : 0))).toEqual([0, 1, 0, 1, 0]);
});

import { expect, test } from "vitest";
import { gridFor, matchColors, rng, sampleImage, seat, sourcePoints } from "./assign";

const colors = (n: number, seed: number, make: (r: () => number) => [number, number, number]) => {
  const next = rng(seed);
  const c = new Uint8Array(n * 3);
  for (let i = 0; i < n; i++) c.set(make(next), i * 3);
  return c;
};
const any = (r: () => number): [number, number, number] => [r() * 255, r() * 255, r() * 255];
const lum = (c: Uint8Array, i: number) => c[i * 3] * 0.299 + c[i * 3 + 1] * 0.587 + c[i * 3 + 2] * 0.114;
const apart = (a: Uint8Array, b: Uint8Array, to: Uint32Array) => {
  let d = 0;
  for (let i = 0; i < to.length; i++)
    d += Math.hypot(a[i * 3] - b[to[i] * 3], a[i * 3 + 1] - b[to[i] * 3 + 1], a[i * 3 + 2] - b[to[i] * 3 + 2]);
  return d / to.length;
};

test("every place is taken exactly once", () => {
  const n = 5000;
  const to = matchColors(colors(n, 1, any), colors(n, 2, any));
  expect(new Set(to).size).toBe(n);
  expect(Math.max(...to)).toBe(n - 1);
});

test("the brightest points take the brightest places", () => {
  const n = 4000;
  const src = colors(n, 3, any), tgt = colors(n, 4, any);
  const to = matchColors(src, tgt);
  const rank = (c: Uint8Array) => {
    const order = Array.from({ length: n }, (_, i) => i).sort((a, b) => lum(c, a) - lum(c, b));
    const r = new Float64Array(n);
    order.forEach((i, k) => { r[i] = k; });
    return r;
  };
  const rs = rank(src), rt = rank(tgt);
  let off = 0;
  for (let i = 0; i < n; i++) off += Math.abs(rs[i] - rt[to[i]]);
  // a band is n / 48 wide: a point lands within its own band of brightness
  expect(off / n).toBeLessThan(n / 48);
});

test("at one brightness, warm points take warm places", () => {
  const n = 2000;
  // red and blue chosen to weigh the same, so only warmth tells them apart
  const two = (r: () => number): [number, number, number] => (r() < 0.5 ? [200, 60, 20] : [48, 104, 252]);
  const src = colors(n, 5, two), tgt = colors(n, 6, two);
  const to = matchColors(src, tgt);
  let same = 0;
  for (let i = 0; i < n; i++) if ((src[i * 3] > 100) === (tgt[to[i] * 3] > 100)) same++;
  expect(same / n).toBeGreaterThan(0.9);
});

test("matched colors sit closer than a shuffle leaves them", () => {
  const n = 6000;
  const src = colors(n, 7, any), tgt = colors(n, 8, any);
  const shuffled = Uint32Array.from({ length: n }, (_, i) => (i * 7919) % n);
  expect(apart(src, tgt, matchColors(src, tgt))).toBeLessThan(apart(src, tgt, shuffled) * 0.75);
});

test("a count that does not match is refused", () => {
  expect(() => matchColors(new Uint8Array(6), new Uint8Array(9))).toThrow();
});

test("a small word keeps every pixel and a large one stays in budget", () => {
  expect(gridFor(30)).toEqual([40, 72]);
  const [gw, gh] = gridFor(3545);
  expect(gw * gh * 3545).toBeLessThanOrEqual(600_000 * 1.1);
  expect(gh / gw).toBeCloseTo(1.8, 0);
});

test("a post's points read their own cell of the atlas", () => {
  // two cells side by side, 2 x 2 px each: the left one red, the right one green
  const data = new Uint8ClampedArray(4 * 2 * 4);
  for (let y = 0; y < 2; y++)
    for (let x = 0; x < 4; x++) data.set(x < 2 ? [255, 0, 0, 255] : [0, 255, 0, 255], (y * 4 + x) * 4);
  const pts = sourcePoints([1, 0], [2, 2], { data, width: 4, cols: 2, cell: [2, 2] });
  expect(pts.home.length).toBe(2 * 4 * 4);
  expect([...pts.color.subarray(0, 3)]).toEqual([0, 255, 0]);
  expect([...pts.color.subarray(12, 15)]).toEqual([255, 0, 0]);
  expect(pts.home[0]).toBe(1);
  expect(pts.home[16]).toBe(0);
});

test("places gather where the picture is bright and stand out by its depth", () => {
  // left half black and far, right half white and near
  const w = 8, h = 4;
  const rgba = new Uint8ClampedArray(w * h * 4), depth = new Uint8ClampedArray(w * h * 4);
  for (let p = 0; p < w * h; p++) {
    const bright = p % w >= w / 2;
    rgba.set(bright ? [255, 255, 255, 255] : [0, 0, 0, 255], p * 4);
    depth[p * 4] = bright ? 255 : 0;
  }
  const n = 4000;
  const t = sampleImage(rgba, w, h, n, { aspect: 2, depth, relief: 0.2, floor: 0.25 });
  let right = 0, near = 0;
  for (let k = 0; k < n; k++) {
    expect(Math.abs(t.pos[k * 3])).toBeLessThanOrEqual(0.5);
    expect(Math.abs(t.pos[k * 3 + 1])).toBeLessThanOrEqual(0.25);
    if (t.pos[k * 3] > 0) { right++; if (t.pos[k * 3 + 2] > 0.09) near++; }
  }
  // white draws 1.25 for every 0.25 black does
  expect(right / n).toBeCloseTo(1.25 / 1.5, 1);
  expect(near).toBe(right);
  const dark = sampleImage(rgba, w, h, n, { aspect: 2, floor: 0 });
  expect(dark.pos.filter((_, k) => k % 3 === 0).every((x) => x >= 0)).toBe(true);
});

test("seated places follow the match", () => {
  const target = { pos: Float32Array.from([0, 0, 0, 1, 1, 1, 2, 2, 2]), color: new Uint8Array(9) };
  expect([...seat(target, Uint32Array.from([2, 0, 1]))]).toEqual([2, 2, 2, 0, 0, 0, 1, 1, 1]);
});

test("up in a post is up in its cell, and across is across", () => {
  // one cell, 2 x 2 px: red top left, green top right, blue bottom left, white bottom right
  const data = Uint8ClampedArray.from([255, 0, 0, 255, 0, 255, 0, 255, 0, 0, 255, 255, 255, 255, 255, 255]);
  const pts = sourcePoints([0], [2, 2], { data, width: 2, cols: 1, cell: [2, 2] });
  const colorAt = (u: number, v: number) => {
    for (let j = 0; j < 4; j++) if (pts.home[j * 4 + 1] === u && pts.home[j * 4 + 2] === v) return [...pts.color.subarray(j * 3, j * 3 + 3)];
    return null;
  };
  expect(colorAt(0.25, 0.75)).toEqual([255, 0, 0]);
  expect(colorAt(0.75, 0.75)).toEqual([0, 255, 0]);
  expect(colorAt(0.25, 0.25)).toEqual([0, 0, 255]);
});

test("the top of a tall picture lands above its foot, within its narrower width", () => {
  // top half white, bottom half black, twice as tall as wide
  const w = 4, h = 8;
  const rgba = new Uint8ClampedArray(w * h * 4);
  for (let p = 0; p < w * h; p++) rgba.set(p < (w * h) / 2 ? [255, 255, 255, 255] : [0, 0, 0, 255], p * 4);
  const t = sampleImage(rgba, w, h, 2000, { aspect: 0.5, floor: 0 });
  for (let k = 0; k < 2000; k++) {
    expect(t.pos[k * 3 + 1]).toBeGreaterThanOrEqual(0);
    expect(t.pos[k * 3 + 1]).toBeLessThanOrEqual(0.5);
    expect(Math.abs(t.pos[k * 3])).toBeLessThanOrEqual(0.25);
  }
});

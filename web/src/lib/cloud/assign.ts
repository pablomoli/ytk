/** Which points a word's posts give, where a picture wants points, and which point goes where. */

export const BUDGET = 600_000; // points one thing is made of; a million still draws, but slower to build
const CELL: [number, number] = [40, 72]; // a cover's pixels in the atlas: more points than this repeat pixels
const BANDS = 48; // brightness bands a match is made within; times 511 must stay under 65536

export type Atlas = {
  /** RGBA, row by row from the top. */
  data: Uint8ClampedArray;
  width: number;
  cols: number;
  cell: [number, number];
};

export type Points = {
  /** Per point: post, across 0..1, up 0..1, a random number. */
  home: Float32Array;
  /** Per point: r, g, b. */
  color: Uint8Array;
};

export type Target = {
  /** Per point: x, y, z, with the picture's longer side spanning -0.5..0.5. */
  pos: Float32Array;
  color: Uint8Array;
};

/** A small seeded generator, so a word gathers the same way every time. */
export function rng(seed: number): () => number {
  let a = seed >>> 0;
  return () => {
    a = (a + 0x6d2b79f5) >>> 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

/** Points across and down each post, so that `posts` of them stay within the budget. */
export function gridFor(posts: number, budget = BUDGET): [number, number] {
  const s = Math.min(1, Math.sqrt(budget / Math.max(1, posts * CELL[0] * CELL[1])));
  return [Math.max(6, Math.round(CELL[0] * s)), Math.max(10, Math.round(CELL[1] * s))];
}

/** Every post's points with the color each one carries, read from the atlas. */
export function sourcePoints(posts: ArrayLike<number>, [gw, gh]: [number, number], atlas: Atlas): Points {
  const per = gw * gh;
  const home = new Float32Array(posts.length * per * 4);
  const color = new Uint8Array(posts.length * per * 3);
  const [cw, ch] = atlas.cell;
  const next = rng(posts.length * 7919 + per);
  for (let k = 0; k < posts.length; k++) {
    const post = posts[k];
    const x0 = (post % atlas.cols) * cw, y0 = Math.floor(post / atlas.cols) * ch;
    for (let j = 0; j < per; j++) {
      const u = ((j % gw) + 0.5) / gw, v = (Math.floor(j / gw) + 0.5) / gh;
      const at = (k * per + j) * 4;
      home[at] = post; home[at + 1] = u; home[at + 2] = v; home[at + 3] = next();
      const px = (Math.min(ch - 1, Math.floor((1 - v) * ch)) + y0) * atlas.width + x0 + Math.min(cw - 1, Math.floor(u * cw));
      color.set(atlas.data.subarray(px * 4, px * 4 + 3), (k * per + j) * 3);
    }
  }
  return { home, color };
}

const light = (c: ArrayLike<number>, i: number) => (c[i] * 77 + c[i + 1] * 150 + c[i + 2] * 29) >> 6; // 0..1020

/** Indices in rising key order; equal keys keep their order. */
function order(keys: Uint16Array, top: number): Uint32Array {
  const start = new Uint32Array(top + 2);
  for (let i = 0; i < keys.length; i++) start[keys[i] + 1]++;
  for (let k = 1; k <= top + 1; k++) start[k] += start[k - 1];
  const out = new Uint32Array(keys.length);
  for (let i = 0; i < keys.length; i++) out[start[keys[i]]++] = i;
  return out;
}

/** Colors in order of brightness band, then from cool to warm within a band. */
function ranked(c: ArrayLike<number>, bands: number): Uint32Array {
  const n = c.length / 3;
  const keys = new Uint16Array(n);
  for (let i = 0; i < n; i++) keys[i] = light(c, i * 3);
  const byLight = order(keys, 1020);
  for (let k = 0; k < n; k++) {
    const i = byLight[k];
    keys[i] = Math.floor((k * bands) / n) * 511 + c[i * 3] - c[i * 3 + 2] + 255;
  }
  return order(keys, bands * 511);
}

/**
 * For each source color, the target place it takes. The brightest sources take the brightest
 * places, and within a band of brightness the warm ones take the warm places, so a picture
 * built from other pictures' pixels keeps its light and some of its color.
 */
export function matchColors(src: ArrayLike<number>, tgt: ArrayLike<number>, bands = BANDS): Uint32Array {
  if (src.length !== tgt.length) throw new Error("as many places as points");
  const a = ranked(src, bands), b = ranked(tgt, bands);
  const to = new Uint32Array(a.length);
  for (let k = 0; k < a.length; k++) to[a[k]] = b[k];
  return to;
}

export type SampleOptions = {
  /** The picture's true width over height; its pixels may be stretched. */
  aspect: number;
  /** A same-sized picture whose red channel is nearness (bright is near), or none. */
  depth?: Uint8ClampedArray | null;
  /** How far the nearest point stands out, as a share of the longer side. */
  relief?: number;
  /** Points a black pixel draws, against 1 for a white one: 0 leaves the dark empty. */
  floor?: number;
  seed?: number;
};

/** `n` places over a picture, more of them where it is bright, each with the color under it. */
export function sampleImage(rgba: Uint8ClampedArray, w: number, h: number, n: number, opts: SampleOptions): Target {
  const { aspect, depth = null, relief = 0.18, floor = 0.3, seed = 1 } = opts;
  const total = w * h;
  const share = new Float64Array(total);
  let sum = 0;
  for (let p = 0; p < total; p++) sum += share[p] = floor + light(rgba, p * 4) / 1020;
  const pos = new Float32Array(n * 3);
  const color = new Uint8Array(n * 3);
  if (sum <= 0) return { pos, color };
  const next = rng(seed);
  const sx = aspect >= 1 ? 1 : aspect, sy = aspect >= 1 ? 1 / aspect : 1; // the longer side is 1
  // evenly spaced draws along the running total: each pixel gets its share, no clumps
  const step = sum / n;
  let want = next() * step, run = 0, p = -1;
  for (let k = 0; k < n; k++) {
    while (run < want && p < total - 1) run += share[++p];
    const px = p % w, py = Math.floor(p / w);
    pos[k * 3] = ((px + next()) / w - 0.5) * sx;
    pos[k * 3 + 1] = (0.5 - (py + next()) / h) * sy;
    pos[k * 3 + 2] = depth ? (depth[p * 4] / 255 - 0.5) * relief : (next() - 0.5) * 0.01;
    color.set(rgba.subarray(p * 4, p * 4 + 3), k * 3);
    want += step;
  }
  return { pos, color };
}

/** The target places in the order the source points take them. */
export function seat(target: Target, to: Uint32Array): Float32Array {
  const out = new Float32Array(to.length * 3);
  for (let i = 0; i < to.length; i++) out.set(target.pos.subarray(to[i] * 3, to[i] * 3 + 3), i * 3);
  return out;
}

// The flower: every theme is one petal, as large as the theme is, filled from its base (the oldest
// note) to its tip (the newest). Notes without a theme are the heart. Pure, so it is tested without a canvas.

export type FlowerSeats = {
  pos: Float32Array;   // n * 3: the tile's center
  nrm: Float32Array;   // n * 3: the petal's upper face there
  up: Float32Array;    // n * 3: toward the petal's tip
  size: Float32Array;  // n * 2: tile scale, then 0..1 how late it leaves the sphere
  reach: number;       // the widest horizontal distance from the stem
};

const GOLD = 0.6180339887;
const SAMPLES = 64;
const OVERLAP = 1.25;   // tiles own this much less room than they cover: a collage, not a mosaic
const SLIM = 0.3;       // a petal's half-width against its length
const WHORL_MAX = 8;
const hash = (x: number) => { const v = Math.sin(x * 12.9898) * 43758.5453; return v - Math.floor(v); };
const rad = (deg: number) => (deg * Math.PI) / 180;

// the outline: closed at the base, widest past the middle, drawn to a point
const outline = (u: number, wobble: number) =>
  Math.pow(Math.sin(Math.PI * Math.pow(u, 0.75)), 0.8) * (1 + 0.1 * Math.sin(7 * Math.PI * u + wobble));

// order: each tile's place in time, any sortable number. tile: a tile's side at scale 1. reach: the flower's radius.
export function flowerSeats(themes: ArrayLike<number>, order: ArrayLike<number>, tile: number, reach = 1.3): FlowerSeats {
  const n = themes.length;
  const pos = new Float32Array(n * 3), nrm = new Float32Array(n * 3), up = new Float32Array(n * 3), size = new Float32Array(n * 2);
  const groups = new Map<number, number[]>();
  for (let i = 0; i < n; i++) {
    const th = themes[i];
    if (!groups.has(th)) groups.set(th, []);
    groups.get(th)!.push(i);
  }
  const heart = groups.get(-1) ?? [];
  groups.delete(-1);
  const petals = [...groups.entries()].sort((a, b) => b[1].length - a[1].length || a[0] - b[0]);
  // whorls, outermost first: the largest themes lie open, the smallest stand around the heart
  const whorls: number[] = [];
  for (let left = petals.length; left > 0; ) {
    const take = Math.min(WHORL_MAX, left <= WHORL_MAX ? left : Math.max(3, Math.ceil(left / 2)));
    whorls.push(take);
    left -= take;
  }
  const a0 = tile * tile;
  const cx = new Float32Array(SAMPLES + 1), cy = new Float32Array(SAMPLES + 1), cz = new Float32Array(SAMPLES + 1);
  const tx = new Float32Array(SAMPLES + 1), ty = new Float32Array(SAMPLES + 1), tz = new Float32Array(SAMPLES + 1);
  const cdf = new Float32Array(SAMPLES + 1);
  let p = 0;
  whorls.forEach((count, j) => {
    const inward = whorls.length > 1 ? j / (whorls.length - 1) : 0;
    for (let q = 0; q < count; q++, p++) {
      const [th, members] = petals[p];
      members.sort((x, y) => order[x] - order[y] || x - y);
      const c = members.length;
      const h1 = hash(th + 1.7), h2 = hash(th + 5.3), h3 = hash(th + 9.1);
      // the outline's area sets the length: a theme twice the size is a petal 1.4 times as long
      let fill = 0;
      cdf[0] = 0;
      for (let m = 1; m <= SAMPLES; m++) { fill += outline((m - 0.5) / SAMPLES, h3 * 6.28) / SAMPLES; cdf[m] = fill; }
      const len = Math.sqrt((c * a0) / OVERLAP / (2 * SLIM * fill)) * (0.92 + 0.16 * h1);
      const wide = (c * a0) / OVERLAP / (2 * len * fill);
      const phi = ((q + 0.5 * (j % 2) + 0.35 * (h2 - 0.5)) / count) * Math.PI * 2;
      const lift0 = rad(42 + 38 * inward), lift1 = rad(-14 + 62 * inward + 20 * (h1 - 0.5));
      const bend = (h2 - 0.5) * 1.1, twist = (h3 - 0.5) * 1.3;
      // the midrib, walked from the stem: it leans over as it goes and curls to one side
      cx[0] = Math.cos(phi) * 0.04; cy[0] = 0; cz[0] = Math.sin(phi) * 0.04;
      for (let m = 0; m <= SAMPLES; m++) {
        const u = m / SAMPLES;
        const el = lift0 + (lift1 - lift0) * u, az = phi + bend * u * u;
        tx[m] = Math.cos(el) * Math.cos(az); ty[m] = Math.sin(el); tz[m] = Math.cos(el) * Math.sin(az);
        if (m < SAMPLES) {
          cx[m + 1] = cx[m] + (tx[m] * len) / SAMPLES; cy[m + 1] = cy[m] + (ty[m] * len) / SAMPLES; cz[m + 1] = cz[m] + (tz[m] * len) / SAMPLES;
        }
      }
      for (let k = 0; k < c; k++) {
        const i = members[k];
        // equal shares of the outline's area, base to tip, so the petal fills evenly
        const want = ((k + 0.5) / c) * fill;
        let m = 1;
        while (m < SAMPLES && cdf[m] < want) m++;
        const f = (want - cdf[m - 1]) / Math.max(1e-6, cdf[m] - cdf[m - 1]);
        const u = (m - 1 + f) / SAMPLES;
        const g = Math.min(SAMPLES, Math.round(u * SAMPLES));
        const v = (2 * ((k * GOLD + h1) % 1) - 1) * 0.9;
        const w = wide * outline(u, h3 * 6.28);
        const az = phi + bend * u * u;
        // side: level and square to the midrib; face: the upper side. Both turn with the petal's twist.
        let sx = -Math.sin(az), sy = 0, sz = Math.cos(az);
        let nx = sy * tz[g] - sz * ty[g], ny = sz * tx[g] - sx * tz[g], nz = sx * ty[g] - sy * tx[g];
        const ct = Math.cos(twist * u), st = Math.sin(twist * u);
        const s2x = sx * ct + nx * st, s2y = sy * ct + ny * st, s2z = sz * ct + nz * st;
        nx = nx * ct - sx * st; ny = ny * ct - sy * st; nz = nz * ct - sz * st;
        sx = s2x; sy = s2y; sz = s2z;
        // cupped across, ruffled along, and no two tiles in one plane
        const cup = 0.55 * w * v * v + 0.05 * len * Math.sin(5 * Math.PI * u) * v + tile * 0.08 * ((k * 0.381) % 1);
        pos[i * 3] = cx[g] + sx * v * w + nx * cup;
        pos[i * 3 + 1] = cy[g] + sy * v * w + ny * cup;
        pos[i * 3 + 2] = cz[g] + sz * v * w + nz * cup;
        const tip = 1.1 * v; // the face leans in with the cup
        const lx = nx - sx * tip, ly = ny - sy * tip, lz = nz - sz * tip, ll = Math.hypot(lx, ly, lz);
        nrm[i * 3] = lx / ll; nrm[i * 3 + 1] = ly / ll; nrm[i * 3 + 2] = lz / ll;
        // each picture a little askew, as if pasted by hand
        const skew = (hash(i + 0.37) - 0.5) * 0.5;
        const ux = tx[g] * Math.cos(skew) + sx * Math.sin(skew), uy = ty[g] * Math.cos(skew) + sy * Math.sin(skew), uz = tz[g] * Math.cos(skew) + sz * Math.sin(skew);
        // the midrib is sampled, the side is not: the two are a hair off square
        const ul = Math.hypot(ux, uy, uz);
        up[i * 3] = ux / ul; up[i * 3 + 1] = uy / ul; up[i * 3 + 2] = uz / ul;
        size[i * 2] = 1;
        size[i * 2 + 1] = 0.25 + 0.75 * (0.6 * u + 0.4 * (1 - inward));
      }
    }
  });
  // the heart: a low dome of seeds in the order sunflowers use
  const dome = Math.sqrt((heart.length * a0) / OVERLAP / Math.PI);
  heart.sort((x, y) => order[x] - order[y] || x - y);
  heart.forEach((i, k) => {
    const r = dome * Math.sqrt((k + 0.5) / heart.length), a = k * Math.PI * (3 - Math.sqrt(5));
    const tilt = 0.9 * (r / Math.max(dome, 1e-6));
    pos[i * 3] = Math.cos(a) * r; pos[i * 3 + 1] = 0.5 * dome * Math.cos(tilt) + tile * 0.08 * ((k * 0.381) % 1); pos[i * 3 + 2] = Math.sin(a) * r;
    nrm[i * 3] = Math.cos(a) * Math.sin(tilt); nrm[i * 3 + 1] = Math.cos(tilt); nrm[i * 3 + 2] = Math.sin(a) * Math.sin(tilt);
    up[i * 3] = Math.cos(a) * Math.cos(tilt); up[i * 3 + 1] = -Math.sin(tilt); up[i * 3 + 2] = Math.sin(a) * Math.cos(tilt);
    size[i * 2] = 1;
    size[i * 2 + 1] = 0.25 * (k / Math.max(1, heart.length));
  });
  // fitted to the reach, tiles and all, and set down so the stem's top sits just under the ring's plane
  let far = 1e-6, low = Infinity;
  for (let i = 0; i < n; i++) { far = Math.max(far, Math.hypot(pos[i * 3], pos[i * 3 + 2])); low = Math.min(low, pos[i * 3 + 1]); }
  const fit = reach / far;
  for (let i = 0; i < n; i++) {
    pos[i * 3] *= fit; pos[i * 3 + 1] = (pos[i * 3 + 1] - low) * fit - 0.12; pos[i * 3 + 2] *= fit;
    size[i * 2] *= fit;
  }
  return { pos, nrm, up, size, reach };
}

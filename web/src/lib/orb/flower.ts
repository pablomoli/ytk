// The plant: every theme is one blossom on its own stem, every note one petal of it, the oldest
// outermost and the newest in the bud. Notes without a theme are the leaves lying around the foot.
// Pure, so it is tested without a canvas.

export type Plant = {
  pos: Float32Array;   // n * 3: the petal's center
  nrm: Float32Array;   // n * 3: the petal's face
  up: Float32Array;    // n * 3: the tile's own up; a wide cover lies on its side so its long edge is the petal's length
  size: Float32Array;  // n * 2: tile scale, then 0..1 how late it leaves the sphere
  stems: number[][];   // one per blossom: x, y, z along the stem, foot first
  stamens: Float32Array; // pairs of points: a filament's foot and its tip
};

export const PLANT_FOOT = -1.15, PLANT_TOP = 1.2;
const TURN = 2.39996; // the golden angle: no two blossoms share a bearing
const RING = 8;       // petals to a whorl
const hash = (x: number) => { const v = Math.sin(x * 12.9898) * 43758.5453; return v - Math.floor(v); };
const rad = (deg: number) => (deg * Math.PI) / 180;
type V = [number, number, number];
const cross = (a: V, b: V): V => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];
const unit = (a: V): V => { const l = Math.hypot(a[0], a[1], a[2]) || 1; return [a[0] / l, a[1] / l, a[2] / l]; };

// order: each tile's place in time. aspects: width over height. tile: a tile's side at scale 1.
export function plant(themes: ArrayLike<number>, order: ArrayLike<number>, aspects: ArrayLike<number>, tile: number): Plant {
  const n = themes.length;
  const pos = new Float32Array(n * 3), nrm = new Float32Array(n * 3), up = new Float32Array(n * 3), size = new Float32Array(n * 2);
  const groups = new Map<number, number[]>();
  for (let i = 0; i < n; i++) {
    if (!groups.has(themes[i])) groups.set(themes[i], []);
    groups.get(themes[i])!.push(i);
  }
  const leaves = groups.get(-1) ?? [];
  groups.delete(-1);
  const blooms = [...groups.entries()].sort((a, b) => b[1].length - a[1].length || a[0] - b[0]);
  const most = blooms.length ? blooms[0][1].length : 1;

  // whorls of petals about an axis: each whorl smaller than the last and standing closer to the axis
  const rosette = (members: number[], c: V, axis: V, reach: number, per: number, lift0: number, lift: number, seed: number, early: number, late: number) => {
    members.sort((x, y) => order[x] - order[y] || x - y);
    const u1 = unit(cross(axis, Math.abs(axis[1]) > 0.95 ? [1, 0, 0] : [0, 1, 0])), u2 = cross(axis, u1);
    const whorls = Math.ceil(members.length / per);
    members.forEach((i, m) => {
      const k = Math.floor(m / per), inRing = Math.min(per, members.length - k * per);
      const th = ((m % per) + 0.5 * (k % 2)) / inRing * Math.PI * 2 + seed * 6.28;
      const el = Math.min(rad(72), lift0 + lift * k);
      const r: V = [0, 1, 2].map((d) => Math.cos(el) * (Math.cos(th) * u1[d] + Math.sin(th) * u2[d]) + Math.sin(el) * axis[d]) as V;
      const len = reach * Math.pow(0.84, k);
      const along = axis[0] * r[0] + axis[1] * r[1] + axis[2] * r[2];
      const face = unit([axis[0] - r[0] * along, axis[1] - r[1] * along, axis[2] - r[2] * along]);
      const ar = aspects[i] || 1;
      for (let d = 0; d < 3; d++) {
        pos[i * 3 + d] = c[d] + axis[d] * (0.02 * reach * k) + r[d] * (0.52 * len + 0.06 * reach);
        nrm[i * 3 + d] = face[d];
      }
      const lie = ar >= 1 ? cross(face, r) : r;
      up.set(lie, i * 3);
      size[i * 2] = len / (tile * Math.sqrt(Math.max(ar, 1 / ar)));
      size[i * 2 + 1] = early + (late - early) * (whorls > 1 ? k / (whorls - 1) : 0);
    });
  };

  const stems: number[][] = [], fil: number[] = [];
  blooms.forEach(([th, members], b) => {
    const t = blooms.length > 1 ? b / (blooms.length - 1) : 0; // 0 the largest and lowest, 1 the smallest at the top
    const big = Math.sqrt(members.length / most);
    const reach = 0.15 + 0.16 * big;
    const az = b * TURN + 0.6;
    const out = (0.3 + 0.5 * Math.pow(1 - t, 0.7)) * (0.8 + 0.4 * hash(th + 2.3));
    const c: V = [Math.cos(az) * out, -0.6 + (PLANT_TOP - 0.15 + 0.6) * Math.pow(t, 0.85), Math.sin(az) * out];
    const tilt = rad(22 + 46 * t);
    const axis: V = [Math.cos(tilt) * Math.cos(az), Math.sin(tilt), Math.cos(tilt) * Math.sin(az)];
    rosette(members, c, axis, reach, RING, rad(10), rad(17), hash(th + 4.1), 0.1 + 0.6 * t, 0.3 + 0.7 * t);
    // the stem: straight up from the foot, then an elbow out to the back of the blossom
    const foot = 0.05 + 0.03 * (b % 4);
    const fx = Math.cos(az + 0.9) * foot, fz = Math.sin(az + 0.9) * foot;
    const elbow = Math.max(PLANT_FOOT + 0.2, c[1] - 0.2 - 0.25 * (1 - t));
    stems.push([
      fx, PLANT_FOOT, fz,
      fx, PLANT_FOOT + 0.6 * (elbow - PLANT_FOOT), fz,
      fx, elbow, fz,
      fx + (c[0] - fx) * 0.8, elbow + 0.02, fz + (c[2] - fz) * 0.8,
      c[0] - axis[0] * 0.1, c[1] - axis[1] * 0.1 - 0.02, c[2] - axis[2] * 0.1,
      c[0], c[1], c[2],
    ]);
    // filaments: a spray out of the heart, leaning every way but backward
    const u1 = unit(cross(axis, [0, 1, 0])), u2 = cross(axis, u1);
    const count = Math.round(12 + 14 * big);
    for (let s = 0; s < count; s++) {
      const a = s * TURN, lean = rad(12 + 50 * Math.sqrt((s + 0.5) / count)), l = reach * (0.75 - 0.3 * hash(th * 7.1 + s));
      for (let d = 0; d < 3; d++) fil.push(c[d]);
      for (let d = 0; d < 3; d++) fil.push(c[d] + l * (Math.cos(lean) * axis[d] + Math.sin(lean) * (Math.cos(a) * u1[d] + Math.sin(a) * u2[d])));
    }
  });
  rosette(leaves, [0, PLANT_FOOT + 0.02, 0], [0, 1, 0], 0.46, 14, rad(4), rad(9), 0.3, 0, 0.25);
  return { pos, nrm, up, size, stems, stamens: Float32Array.from(fil) };
}

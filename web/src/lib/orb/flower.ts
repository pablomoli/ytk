// The plant: the sphere's own points, seated again. Nothing is added and nothing is cut: every note is
// still one tile, and only where it sits changes. A theme is one branch off the trunk: its oldest notes
// are the branch, the next a leaf, the rest the flower head, seeded the way a sunflower seeds, newest
// at the heart. Notes without a theme are the trunk and the roots. Pure, so it is tested without a canvas.

export type Plant = {
  pos: Float32Array;   // n * 3: the tile's center
  nrm: Float32Array;   // n * 3: the surface's face there
  up: Float32Array;    // n * 3: the way the plant grows there
  size: Float32Array;  // n * 2: tile scale, then 0..1 how far along the plant's growth it sits
};

export const PLANT_FOOT = -1.15;
const TRUNK = 1.45;   // the trunk's height
const TURN = 2.39996; // the golden angle
const GOLD = 0.6180339887;
const hash = (x: number) => { const v = Math.sin(x * 12.9898) * 43758.5453; return v - Math.floor(v); };
type V = [number, number, number];
const cross = (a: V, b: V): V => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];
const unit = (a: V): V => { const l = Math.hypot(a[0], a[1], a[2]) || 1; return [a[0] / l, a[1] / l, a[2] / l]; };
const mix = (a: V, wa: number, b: V, wb: number, c: V = [0, 0, 0], wc = 0): V =>
  [a[0] * wa + b[0] * wb + c[0] * wc, a[1] * wa + b[1] * wb + c[1] * wc, a[2] * wa + b[2] * wb + c[2] * wc];
// the trunk leans one way and then the other as it climbs
const trunk = (s: number): V => [0.11 * Math.sin(2.4 * s + 0.5) * s, PLANT_FOOT + s * TRUNK, 0.09 * Math.sin(3.1 * s + 2) * s];

// order: each tile's place in time. tile: a tile's side at scale 1.
export function plant(themes: ArrayLike<number>, order: ArrayLike<number>, tile: number): Plant {
  const n = themes.length;
  const pos = new Float32Array(n * 3), nrm = new Float32Array(n * 3), up = new Float32Array(n * 3), size = new Float32Array(n * 2);
  const seat = (i: number, at: V, face: V, grow: V, scale: number, when: number) => {
    // the growth direction is squared to the face, so a tile never shears
    const f = unit(face), d = f[0] * grow[0] + f[1] * grow[1] + f[2] * grow[2];
    pos.set(at, i * 3); nrm.set(f, i * 3); up.set(unit([grow[0] - f[0] * d, grow[1] - f[1] * d, grow[2] - f[2] * d]), i * 3);
    size[i * 2] = scale; size[i * 2 + 1] = Math.min(1, Math.max(0, when));
  };
  const groups = new Map<number, number[]>();
  for (let i = 0; i < n; i++) {
    if (!groups.has(themes[i])) groups.set(themes[i], []);
    groups.get(themes[i])!.push(i);
  }
  const byAge = (m: number[]) => m.sort((x, y) => order[x] - order[y] || x - y);
  const wood = byAge(groups.get(-1) ?? []);
  groups.delete(-1);
  const branches = [...groups.entries()].sort((a, b) => b[1].length - a[1].length || a[0] - b[0]);

  // roots first, spreading over the ground, then the trunk wound upward
  const rootCount = Math.round(wood.length * 0.3), ROOTS = 5;
  wood.forEach((i, j) => {
    if (j < rootCount) {
      const r = j % ROOTS, v = (Math.floor(j / ROOTS) + 0.5) / Math.max(1, Math.ceil(rootCount / ROOTS));
      const az = r * ((Math.PI * 2) / ROOTS) + 0.4 + 0.5 * Math.sin(v * 5 + r * 1.7) * v;
      const out: V = [Math.cos(az), 0, Math.sin(az)];
      seat(i, [out[0] * (0.05 + 0.55 * v), PLANT_FOOT - 0.03 - 0.07 * v * v, out[2] * (0.05 + 0.55 * v)], [-out[0] * 0.3, 1, -out[2] * 0.3], out, 0.5 - 0.15 * v, 0.12 * v);
    } else {
      const k = j - rootCount, s = (k + 0.5) / (wood.length - rootCount), a = k * TURN, girth = 0.016 + 0.05 * (1 - 0.7 * s);
      const c = trunk(s), out: V = [Math.cos(a), 0, Math.sin(a)];
      seat(i, [c[0] + out[0] * girth, c[1], c[2] + out[2] * girth], out, [0, 1, 0], 0.62 - 0.12 * s, 0.25 * s);
    }
  });

  branches.forEach(([th, members], b) => {
    byAge(members);
    const c = members.length;
    const t = branches.length > 1 ? b / (branches.length - 1) : 0; // 0 the largest and lowest, 1 the smallest at the top
    const h1 = hash(th + 1.7), h2 = hash(th + 5.3), h3 = hash(th + 9.1);
    const s0 = 0.22 + 0.78 * t, az = b * TURN + 0.6;
    const out: V = [Math.cos(az), 0, Math.sin(az)], side: V = [-Math.sin(az), 0, Math.cos(az)];
    const reach = (0.95 - 0.55 * t) * (0.85 + 0.3 * h1), rise = 0.22 + 0.68 * t;
    // the branch climbs, arches over and lets its head nod; no two curl the same way
    const p0 = trunk(s0);
    const p1 = mix(p0, 1, out, reach * 0.3, side, (h2 - 0.5) * 0.4); p1[1] += rise * 1.15 + 0.18;
    const p2 = mix(p0, 1, out, reach, side, (h3 - 0.5) * 0.25); p2[1] += rise;
    const at = (u: number): V => mix(p0, (1 - u) * (1 - u), p1, 2 * u * (1 - u), p2, u * u);
    const dir = (u: number): V => unit(mix(p0, -2 * (1 - u), p1, 2 - 4 * u, p2, 2 * u));
    const stemN = Math.max(3, Math.round(c * 0.17)), leafN = c >= 18 ? Math.round(c * 0.16) : 0, headN = c - stemN - leafN;
    const born = 0.25 * s0;
    members.forEach((i, m) => {
      if (m < stemN) {
        // strung along the branch, wound once around it so it has some body
        const u = 0.05 + 0.87 * ((m + 0.5) / stemN), d = dir(u), a = m * TURN;
        const w1 = unit(cross(d, [0, 1, 0])), w2 = cross(d, w1);
        const face = mix(w1, Math.cos(a), w2, Math.sin(a));
        seat(i, mix(at(u), 1, face, 0.012), face, d, 0.56 - 0.1 * u, born + 0.35 * u);
      } else if (m < stemN + leafN) {
        // a leaf off the middle of the branch: pointed, filled evenly, drooping toward its tip
        const k = m - stemN, v = (k + 0.5) / leafN, d = dir(0.45), flip = h1 > 0.5 ? 1 : -1;
        const along = unit(mix(side, flip, d, 0.45, [0, -1, 0], 0.2));
        const across = unit(cross(along, [0, 1, 0]));
        const len = Math.sqrt((leafN * tile * tile * 0.36) / 0.3), half = 0.21 * len * Math.pow(Math.sin(Math.PI * Math.pow(v, 0.8)), 0.8);
        const lat = (2 * ((k * GOLD + h2) % 1) - 1) * half;
        const p = mix(at(0.45), 1, along, len * v + 0.02, across, lat); p[1] -= 0.3 * len * v * v;
        const face = cross(across, along); if (face[1] < 0) { face[0] = -face[0]; face[1] = -face[1]; face[2] = -face[2]; }
        seat(i, p, mix(face, 1, along, 0.6 * v), along, 0.6, born + 0.2 + 0.1 * v);
      } else {
        // the head: a sunflower's seeding on a shallow cup or dome, its rim drawn into lobes
        const k = headN - 1 - (m - stemN - leafN); // the newest note is the innermost seed
        const rho = Math.sqrt((k + 0.5) / headN), a = k * TURN + h2 * 6.28;
        const axis = unit(mix(dir(1), 1, [0, 1, 0], 0.7));
        const u1 = unit(cross(axis, Math.abs(axis[1]) > 0.95 ? [1, 0, 0] : [0, 1, 0])), u2 = cross(axis, u1);
        const radius = Math.sqrt((headN * tile * tile * 0.5) / Math.PI);
        const cup = -0.45 + 1.3 * h3, lobes = 5 + Math.floor(h1 * 3);
        const r = rho * (1 + 0.2 * rho * rho * Math.cos(lobes * a));
        const spoke = mix(u1, Math.cos(a), u2, Math.sin(a));
        seat(i, mix(p2, 1, spoke, radius * r, axis, cup * radius * r * r), mix(axis, 1, spoke, -2 * cup * r), mix(spoke, 1, axis, 2 * cup * r), 0.78 - 0.2 * (1 - rho), born + 0.35 + 0.3 * (1 - rho));
      }
    });
  });
  return { pos, nrm, up, size };
}

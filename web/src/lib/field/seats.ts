/* Where each post sits, per form. A seat is a center and the way its face points;
   every form is only a different set of seats for the same posts. */

export type Seats = { pos: Float32Array; nrm: Float32Array };

const make = (n: number): Seats => ({ pos: new Float32Array(n * 3), nrm: new Float32Array(n * 3) });

export function sphereSeats(layout: ArrayLike<ArrayLike<number>>): Seats {
  const n = layout.length;
  const s = make(n);
  for (let i = 0; i < n; i++) {
    const [x, y, z] = [layout[i][0], layout[i][1], layout[i][2]];
    s.pos.set([x, y, z], i * 3);
    s.nrm.set([x, y, z], i * 3);
  }
  return s;
}

/** 0..1 place of each value in the sorted order; ties keep their index order, nulls go last. */
export function ranks(values: ArrayLike<number | null>): Float32Array {
  const n = values.length;
  const order = Array.from({ length: n }, (_, i) => i).sort((a, b) => {
    const [x, y] = [values[a], values[b]];
    if (x === null || y === null) return x === y ? a - b : x === null ? 1 : -1;
    return x - y || a - b;
  });
  const out = new Float32Array(n);
  order.forEach((i, r) => {
    out[i] = n > 1 ? r / (n - 1) : 0;
  });
  return out;
}

export const PLANE_HALF = 1.7;

/** A flat sheet: across by the first word's rank, up by the second's. */
export function planeSeats(across: ArrayLike<number>, up: ArrayLike<number>): Seats {
  const n = across.length;
  const s = make(n);
  const [x, y] = [ranks(across), ranks(up)];
  for (let i = 0; i < n; i++) {
    // a hair of depth so two posts at one place do not flicker
    s.pos.set([(x[i] * 2 - 1) * PLANE_HALF, (y[i] * 2 - 1) * PLANE_HALF, (i % 97) * 0.0004], i * 3);
    s.nrm.set([0, 0, 1], i * 3);
  }
  return s;
}

export const COIL = { turns: 11, lanes: 3, radius: 1.25, height: 2.7 };

/** A ribbon wound upward, oldest post at the foot. */
export function coilSeats(day: ArrayLike<number | null>): Seats {
  const n = day.length;
  const s = make(n);
  const r = ranks(day);
  const pitch = COIL.height / COIL.turns;
  for (let i = 0; i < n; i++) {
    const place = Math.round(r[i] * (n - 1));
    const along = Math.floor(place / COIL.lanes) / Math.ceil(n / COIL.lanes);
    const lane = (place % COIL.lanes) - (COIL.lanes - 1) / 2;
    const a = along * COIL.turns * Math.PI * 2;
    const y = (along - 0.5) * COIL.height + lane * (pitch / (COIL.lanes + 0.6));
    s.pos.set([Math.sin(a) * COIL.radius, y, Math.cos(a) * COIL.radius], i * 3);
    s.nrm.set([Math.sin(a), 0, Math.cos(a)], i * 3);
  }
  return s;
}

const smooth = (a: number, b: number, x: number) => {
  const t = Math.min(1, Math.max(0, (x - a) / (b - a)));
  return t * t * (3 - 2 * t);
};

/** How formed each post's picture is, 0 dust to 1 whole, and which way a taught post leans. */
export function forms(
  keys: string[],
  word: { yes: string[]; seen: string[]; no: string[]; p: Record<string, number> } | null,
  sure: number,
): { form: Float32Array; lift: Float32Array; formed: number } {
  const n = keys.length;
  const form = new Float32Array(n);
  const lift = new Float32Array(n);
  if (!word) return { form: form.fill(1), lift, formed: n };
  const [yes, no] = [new Set(word.yes), new Set(word.no)];
  let formed = 0;
  for (let i = 0; i < n; i++) {
    const k = keys[i];
    if (yes.has(k)) [form[i], lift[i]] = [1, 1];
    else if (no.has(k)) [form[i], lift[i]] = [0, -1];
    else form[i] = k in word.p ? smooth(sure - 0.1, sure + 0.1, word.p[k]) : 0;
    if (form[i] > 0.5) formed++;
  }
  return { form, lift, formed };
}

/** The unjudged post to look at next: among the nearest, the one the model is least sure of. */
export function nextUnsure(
  seats: Seats,
  from: number,
  judged: (i: number) => boolean,
  p: (i: number) => number | undefined,
  sure: number,
  among = 16,
): number | null {
  const n = seats.pos.length / 3;
  const d = (i: number) =>
    (seats.pos[i * 3] - seats.pos[from * 3]) ** 2 +
    (seats.pos[i * 3 + 1] - seats.pos[from * 3 + 1]) ** 2 +
    (seats.pos[i * 3 + 2] - seats.pos[from * 3 + 2]) ** 2;
  const near = Array.from({ length: n }, (_, i) => i)
    .filter((i) => i !== from && !judged(i))
    .sort((a, b) => d(a) - d(b))
    .slice(0, among);
  if (!near.length) return null;
  return near.reduce((best, i) =>
    Math.abs((p(i) ?? sure) - sure) < Math.abs((p(best) ?? sure) - sure) ? i : best,
  );
}

/** Posts to stand beside `from`, a list per group: each group's nearest that no earlier group took. */
export function kinGroups(near: number[][][], from: number, rows: number): number[][] {
  const taken = new Set([from]);
  return near.map((perPost) => {
    const out: number[] = [];
    for (const j of perPost[from] ?? []) {
      if (out.length === rows) break;
      if (j < 0 || taken.has(j)) continue;
      taken.add(j);
      out.push(j);
    }
    return out;
  });
}

/** Form by rank: the top `1 - sure` of `values` form, the rest stay dust. */
export function formsByRank(values: ArrayLike<number>, sure: number): { form: Float32Array; lift: Float32Array; formed: number } {
  const r = ranks(values);
  const form = new Float32Array(r.length);
  let formed = 0;
  for (let i = 0; i < r.length; i++) {
    form[i] = smooth(sure - 0.04, sure + 0.04, r[i]);
    if (form[i] > 0.5) formed++;
  }
  return { form, lift: new Float32Array(r.length), formed };
}

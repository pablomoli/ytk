import { expect, test } from "vitest";
import { createGestures, placeDepth, readHand, stepGestures, toMirror } from "./gestures";
import type { Controls, Frame, HandPose, Vec3 } from "./types";

const DT = 1 / 30;

// knuckle place (hand sizes; wrist at 0, middle knuckle straight up) and the three bone lengths
const FINGERS = [
  { base: [-0.3, 0.9], bones: [0.42, 0.25, 0.2] },
  { base: [0, 1], bones: [0.47, 0.28, 0.2] },
  { base: [0.26, 0.92], bones: [0.43, 0.26, 0.2] },
  { base: [0.48, 0.76], bones: [0.33, 0.2, 0.18] },
];
const BEND = [90, 100, 80].map((d) => (d * Math.PI) / 180); // each joint's bend at full curl

type Shape = {
  curl?: number | number[]; // 0 straight to 1 folded; one value or one per finger
  at?: Vec3; // wrist
  scale?: number;
  rz?: number;
  ry?: number;
  side?: "left" | "right";
};

/** A palm facing the viewer: fingers bend toward +z about the hand's own x axis. */
function points({ curl = 0, at = [0, 0, 0], scale = 0.3, rz = 0, ry = 0 }: Shape = {}): Float32Array {
  const local: Vec3[] = [[0, 0, 0]];
  for (const [x, y] of [[-0.35, 0.25], [-0.6, 0.5], [-0.78, 0.7], [-0.9, 0.88]]) local.push([x, y, 0.1]);
  FINGERS.forEach((f, k) => {
    const c = typeof curl === "number" ? curl : curl[k];
    let [y, z, bend] = [f.base[1], 0, 0];
    local.push([f.base[0], y, z]);
    f.bones.forEach((len, j) => {
      bend += c * BEND[j];
      y += Math.cos(bend) * len;
      z += Math.sin(bend) * len;
      local.push([f.base[0], y, z]);
    });
  });
  const out = new Float32Array(63);
  local.forEach(([x, y, z], i) => {
    const [x1, z1] = [x * Math.cos(ry) + z * Math.sin(ry), -x * Math.sin(ry) + z * Math.cos(ry)];
    const [x2, y2] = [x1 * Math.cos(rz) - y * Math.sin(rz), x1 * Math.sin(rz) + y * Math.cos(rz)];
    out.set([at[0] + x2 * scale, at[1] + y2 * scale, at[2] + z1 * scale], i * 3);
  });
  return out;
}

const hand = (s: Shape = {}): HandPose => readHand(points(s), s.side ?? "right");
const POINT = [0, 1, 1, 1];

function run(s: ReturnType<typeof createGestures>, hands: HandPose[], seconds: number): Controls {
  let c = stepGestures(s, frame(hands), DT);
  for (let t = DT; t < seconds - 1e-9; t += DT) c = stepGestures(s, frame(hands), DT);
  return c;
}
const frame = (hands: HandPose[]): Frame => ({ t: 0, aspect: 4 / 3, hands, face: null });

/** Two like hands whose palms sit `span` apart on a line turned by roll (about z) then yaw (about y). */
function pair(span: number, roll = 0, yaw = 0): HandPose[] {
  const [x, y] = [(Math.cos(roll) * span) / 2, (Math.sin(roll) * span) / 2];
  const end = (sign: number): Vec3 => [sign * x * Math.cos(yaw), sign * y, -sign * x * Math.sin(yaw)];
  return [hand({ at: end(-1), side: "right" }), hand({ at: end(1), side: "left" })];
}

test("a fist reads closed, a flat hand open, and open falls as the fingers curl", () => {
  expect(hand({ curl: 1 }).open).toBeLessThan(0.15);
  expect(hand({ curl: 0 }).open).toBeGreaterThan(0.85);
  const steps = Array.from({ length: 21 }, (_, i) => hand({ curl: i / 20 }).open);
  for (let i = 1; i < steps.length; i++) expect(steps[i]).toBeLessThanOrEqual(steps[i - 1]);
  expect(steps[10]).toBeGreaterThan(0.2);
  expect(steps[10]).toBeLessThan(0.8);
});

test("open does not change with the hand's size, place or turn", () => {
  for (const curl of [0, 0.4, 0.7, 1]) {
    const base = hand({ curl }).open;
    for (const scale of [0.15, 0.6]) expect(hand({ curl, scale, at: [0.4, -0.2, 0.3] }).open).toBeCloseTo(base, 5);
    for (const rz of [0.7, 2, -2.6]) expect(hand({ curl, rz }).open).toBeCloseTo(base, 5);
    for (const ry of [0.6, -1.2, 3]) expect(hand({ curl, ry }).open).toBeCloseTo(base, 5);
  }
});

test("size is wrist to middle knuckle and the palm is the mean of wrist and knuckles", () => {
  const h = hand({ scale: 0.4, at: [0.5, 0.1, -0.2], rz: 1 });
  expect(h.size).toBeCloseTo(0.4);
  const flat = hand({ scale: 1 });
  expect(flat.palm[0]).toBeCloseTo((-0.3 + 0 + 0.26 + 0.48) / 5);
  expect(flat.palm[1]).toBeCloseTo((0.9 + 1 + 0.92 + 0.76) / 5);
  expect(flat.palm[2]).toBeCloseTo(0);
});

test("pointing is the index out with the other three curled", () => {
  expect(hand({ curl: POINT }).pointing).toBe(true);
  expect(hand({ curl: POINT, scale: 0.1, rz: 2, ry: -0.8 }).pointing).toBe(true);
  expect(hand({ curl: 0 }).pointing).toBe(false);
  expect(hand({ curl: 1 }).pointing).toBe(false);
  expect(hand({ curl: [0, 0, 1, 1] }).pointing).toBe(false);
  expect(hand({ curl: [0.8, 1, 1, 1] }).pointing).toBe(false);
});

test("one hand sets gather to how closed it is, eased without overshoot", () => {
  const s = createGestures();
  expect(run(s, [hand({ curl: 0 })], 1).gather).toBeCloseTo(0, 3);
  const fist = hand({ curl: 1 });
  const seen: number[] = [];
  for (let i = 0; i < 45; i++) seen.push(stepGestures(s, frame([fist]), DT).gather!);
  for (let i = 1; i < seen.length; i++) expect(seen[i]).toBeGreaterThanOrEqual(seen[i - 1]);
  expect(Math.max(...seen)).toBeLessThanOrEqual(1);
  // one time constant (0.12 s) covers 1 - 1/e of the way; frame 4 is 0.133 s in
  expect(seen[3]).toBeGreaterThan(0.6);
  expect(seen[3]).toBeLessThan(0.75);
  expect(seen[44]).toBeCloseTo(1, 3);
  const c = stepGestures(s, frame([fist]), DT);
  expect([c.present, c.wind, c.hold]).toEqual([true, [], null]);
});

test("a pointing hand leaves gather alone and stirs at the fingertip", () => {
  const s = createGestures();
  run(s, [hand({ curl: 1 })], 1);
  const h = hand({ curl: POINT, at: [0.3, 0.2, 0.1], side: "left" });
  const first = stepGestures(s, frame([h]), DT);
  expect(first.gather).toBeNull();
  expect(first.wind).toHaveLength(1);
  expect(first.wind[0].at).toEqual(Array.from(h.points.slice(24, 27)));
  expect(first.wind[0].strength).toBeCloseTo(DT / 0.2);
  expect(run(s, [h], 0.1).wind[0].strength).toBeLessThan(1);
  expect(run(s, [h], 0.2).wind[0].strength).toBe(1);
  // the strength starts over once the finger folds
  stepGestures(s, frame([hand({ curl: 1 })]), DT);
  expect(stepGestures(s, frame([h]), DT).wind[0].strength).toBeCloseTo(DT / 0.2);
});

test("gather picks up where it was after pointing", () => {
  const s = createGestures();
  run(s, [hand({ curl: 1 })], 1);
  run(s, [hand({ curl: POINT })], 0.5);
  expect(stepGestures(s, frame([hand({ curl: 1 })]), DT).gather).toBeCloseTo(1, 3);
});

test("two hands hold: scale follows the distance between the palms", () => {
  const s = createGestures();
  const start = stepGestures(s, frame(pair(0.8)), DT);
  expect(start.hold).toEqual({ scale: 1, roll: 0, yaw: 0 });
  expect(start.gather).toBeNull();
  expect(start.wind).toEqual([]);
  const wide = run(s, pair(1.2), 1.5).hold!;
  expect(wide.scale).toBeCloseTo(1.5, 3);
  expect(wide.roll).toBeCloseTo(0, 5);
  expect(wide.yaw).toBeCloseTo(0, 5);
});

test("roll and yaw follow the line between the palms and keep counting past a half turn", () => {
  for (const which of ["roll", "yaw"] as const) {
    const s = createGestures();
    const at = (a: number) => (which === "roll" ? pair(0.8, a) : pair(0.8, 0, a));
    stepGestures(s, frame(at(0)), DT);
    let last = 0;
    for (let a = 0.1; a < 4.05; a += 0.1) {
      const now = stepGestures(s, frame(at(a)), DT).hold![which];
      expect(now).toBeGreaterThan(last);
      last = now;
    }
    const end = run(s, at(4), 1.5).hold!;
    expect(end[which]).toBeCloseTo(4, 3);
    expect(end[which === "roll" ? "yaw" : "roll"]).toBeCloseTo(0, 3);
    expect(end.scale).toBeCloseTo(1, 3);
    expect(run(s, at(3.5), 1.5).hold![which]).toBeCloseTo(3.5, 3);
  }
});

test("the hold does not care which order the hands arrive in", () => {
  const s = createGestures();
  stepGestures(s, frame(pair(0.8)), DT);
  const turned = pair(0.8, 0.5);
  run(s, turned, 1);
  expect(run(s, [turned[1], turned[0]], 1).hold!.roll).toBeCloseTo(0.5, 3);
});

test("a hand leaving ends the hold and the next grab starts fresh", () => {
  const s = createGestures();
  stepGestures(s, frame(pair(0.8)), DT);
  run(s, pair(1.6, 1, 0.5), 1.5);
  const one = run(s, [hand({ curl: 0 })], 0.5);
  expect(one.hold).toBeNull();
  expect(one.gather).not.toBeNull();
  expect(stepGestures(s, frame(pair(0.4, 2)), DT).hold).toEqual({ scale: 1, roll: 0, yaw: 0 });
});

test("in a hold only the pointing hand stirs", () => {
  const s = createGestures();
  const a = hand({ curl: POINT, at: [-0.4, 0, 0], side: "right" });
  const b = hand({ curl: 0, at: [0.4, 0, 0], side: "left" });
  const c = run(s, [a, b], 0.5);
  expect(c.wind).toEqual([{ at: Array.from(a.points.slice(24, 27)), strength: 1 }]);
  expect(c.hold).not.toBeNull();
  const both = run(s, [a, hand({ curl: POINT, at: [0.4, 0, 0], side: "left" })], 0.5);
  expect(both.wind.map((w) => w.strength)).toEqual([1, 1]);
});

test("no hands asks for nothing", () => {
  const c = stepGestures(createGestures(), frame([]), DT);
  expect(c).toEqual({ present: false, gather: null, wind: [], hold: null });
});

test("a dropout under a quarter second keeps the hand; a longer one lets go", () => {
  const s = createGestures();
  run(s, [hand({ curl: 1 })], 0.5);
  expect(run(s, [], 0.2).present).toBe(true);
  expect(run(s, [hand({ curl: 1 })], 0.1).present).toBe(true);
  expect(run(s, [], 0.2).present).toBe(true);
  expect(run(s, [], 0.1).present).toBe(false);
  expect(run(s, [], 0.1)).toEqual({ present: false, gather: null, wind: [], hold: null });
});

test("a short dropout of one hand does not restart the hold", () => {
  const s = createGestures();
  stepGestures(s, frame(pair(0.8)), DT);
  const wide = pair(1.2);
  run(s, wide, 1.5);
  expect(run(s, [wide[0]], 0.2).hold!.scale).toBeCloseTo(1.5, 3);
  expect(run(s, wide, 0.1).hold!.scale).toBeCloseTo(1.5, 3);
  expect(run(s, [wide[0]], 0.3).hold).toBeNull();
});

test("toMirror flips x, turns y up, and scales to the frame", () => {
  const m = toMirror([{ x: 0, y: 0, z: 0 }, { x: 1, y: 1, z: -0.1 }, { x: 0.5, y: 0.5, z: 0.05 }], 4 / 3);
  const want = [4 / 3, 1, 0, -4 / 3, -1, (0.2 * 4) / 3, 0, 0, (-0.1 * 4) / 3];
  want.forEach((v, i) => expect(m[i]).toBeCloseTo(v, 5));
});

test("placeDepth brings a bigger hand nearer and leaves its shape alone", () => {
  const z = (scale: number) => readHand(placeDepth(points({ scale })), "right").palm[2];
  expect(z(0.33)).toBeCloseTo(0, 5);
  expect(z(0.5)).toBeGreaterThan(z(0.33));
  expect(z(0.2)).toBeLessThan(z(0.33));
  expect(readHand(placeDepth(points({ curl: 0.4, scale: 0.2 })), "right").open).toBeCloseTo(hand({ curl: 0.4 }).open, 5);
});

test("raised fingers are told apart from curled ones", () => {
  expect(hand({ curl: [0, 1, 1, 1] }).fingers).toEqual([true, false, false, false]);
  expect(hand({ curl: [0, 0, 1, 1] }).fingers).toEqual([true, true, false, false]);
  expect(hand({ curl: [1, 1, 1, 0] }).fingers).toEqual([false, false, false, true]);
  expect(hand({ curl: 1 }).fingers).toEqual([false, false, false, false]);
  expect(hand({ curl: 0, scale: 0.12, rz: 1.1 }).fingers).toEqual([true, true, true, true]);
});

test("the palm's direction stands on the palm and turns with the hand", () => {
  const flat = hand({ curl: 0 }).normal;
  expect(Math.abs(flat[2])).toBeGreaterThan(0.95);
  const side = hand({ curl: 0, ry: Math.PI / 2 }).normal;
  expect(Math.abs(side[0])).toBeGreaterThan(0.95);
  const rolled = hand({ curl: 0, rz: 0.8 }).normal;
  expect(Math.abs(rolled[2])).toBeGreaterThan(0.95);
  expect(Math.hypot(...hand({ curl: 0.5, ry: 0.4, rz: 0.3 }).normal)).toBeCloseTo(1, 5);
});

test("pinch does not depend on how large or where the hand is", () => {
  const base = hand({ curl: 0.3 }).pinch;
  expect(Number.isFinite(base)).toBe(true);
  expect(hand({ curl: 0.3, scale: 0.7, at: [0.5, 0.2, -0.3] }).pinch).toBeCloseTo(base, 5);
});
